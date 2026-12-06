"""Step 1: parse a CyberLink PowerDirector .pds project into a neutral JSON model.

Usage: python parse_pds.py <project.pds> <out.json>
Read-only on the .pds file. Format details are in docs/development-notes.md.
"""
import base64, re, sys, json, struct, xml.etree.ElementTree as ET

TICKS = 10_000_000  # PowerDirector time unit = 100 ns

def decode_motion(hexstr):
    """VIDEO_MOTIONPARAM: 76 bytes = [count][?] + keyframes of (cx, cy, w, h) normalized source rects."""
    if not hexstr:
        return None
    b = bytes.fromhex(hexstr)
    n = len(b) // 4
    ints = struct.unpack('<%di' % n, b)
    flts = struct.unpack('<%df' % n, b)
    count = ints[0]
    raw = {'raw_ints': ints, 'raw_floats': [round(f, 6) for f in flts]}
    # Only layout decoded so far: 76 bytes, count 2, dword 2..5 = start rect, dword 11..14 = end rect.
    # Anything else (e.g. a 40-byte blob seen on one video clip) is kept raw and flagged,
    # so the converter can warn instead of guessing.
    if len(b) != 76 or count != 2:
        return {'count': count, 'keyframes': [], 'unknown_layout': True, 'bytes': len(b), **raw}
    kfs = [{'t': 0.0, 'cx': flts[2], 'cy': flts[3], 'w': flts[4], 'h': flts[5]},
           {'t': 1.0, 'cx': flts[11], 'cy': flts[12], 'w': flts[13], 'h': flts[14]}]
    return {'count': count, 'keyframes': kfs, **raw}

def decode_title(script_b64):
    """A title clip (TYPE="TEMPLATE") keeps its design in SCRIPTBUFFER: base64 of UTF-16 XML. Each MetaString is
    one block of text; its MetaCharacter elements give the characters (Value = code point) and their line.
    Returns [{'text', 'font', 'left', 'top', 'width', 'height'}], positions in the template's own units."""
    try:
        xml = base64.b64decode(script_b64).decode('utf-16-le', 'ignore')
    except Exception:
        return []
    out = []
    for seg in xml.split('<MetaString ')[1:]:
        head = seg[:seg.index('>')] if '>' in seg else seg
        num = lambda k: float((re.search(k + r'="([^"]*)"', head) or [0, 0])[1] or 0)
        lines = {}
        for m in re.finditer(r'<MetaCharacter [^>]*?Value="(\d+)"[^>]*?LineIndex="(\d+)"', seg):
            lines.setdefault(int(m.group(2)), []).append(chr(int(m.group(1))))
        text = '\n'.join(''.join(v).strip() for _, v in sorted(lines.items())).strip()
        face = re.search(r'Facename="([^"]*)"', seg)
        if text:
            out.append({'text': text, 'font': face.group(1) if face else None, 'left': num('Left'),
                        'top': num('Top'), 'width': num('Width'), 'height': num('Height')})
    return out


def main(pds_path, out_path):
    outer = ET.parse(pds_path).getroot()
    playable = outer.find('Aurora/Playable')
    buf = playable.find('TimelineChunk/Buffer').text
    inner = ET.fromstring(buf.encode('utf-8'))
    info = inner.find('INFORMATION').attrib
    tl = inner.find('TITLE/TIMELINE')
    fps = float(tl.attrib['FRAMERATE'])

    media = {}
    for slot in inner.find('LIBRARY'):
        for obj in slot:
            media[obj.attrib['ID']] = {
                'id': obj.attrib['ID'], 'kind': obj.tag.replace('OBJECT', '').lower(),
                'name': obj.attrib['NAME'], 'src': obj.attrib['SRC'],
            }

    tracks = []
    for tr in tl.findall('TRACK'):
        clips = []
        for c in tr.findall('CLIP'):
            a = c.attrib
            is_title = a['TYPE'] == 'TEMPLATE'      # a title: its IDREF is not a library file (it reads 0)
            clip = {
                'id': int(a['ID']), 'media_id': None if is_title else a['IDREF'],
                'media_name': '(title)' if is_title else media[a['IDREF']]['name'],
                'media_kind': 'title' if is_title else media[a['IDREF']]['kind'], 'type': a['TYPE'],
                'start_s': int(a['START']) / TICKS, 'stop_s': int(a['STOP']) / TICKS,
                'media_in_s': int(a['MEDIASTART']) / TICKS, 'media_out_s': int(a['MEDIASTOP']) / TICKS,
                'gain': float(a.get('FGAIN', '1')),
            }
            ed = c.find('EXTRA_DATA')
            params = {p.attrib['NAME']: p.attrib['VALUE'] for p in ed.findall('PARAM')} if ed is not None else {}
            if is_title:
                clip['title'] = {'name': params.get('TITLE_USERDATA_ALIAS', ''),
                                 'strings': decode_title(a.get('SCRIPTBUFFER', ''))}
                clip['media_name'] = '(title) ' + ' '.join(clip['title']['name'].split())
            if tr.attrib['TYPE'] == 'VIDEO':
                clip['rotate_angle'] = int(params.get('VIDEO_ROTATE_ANGLE', '0'))
                clip['motion_style'] = int(params.get('VIDEO_USERDATA_MOTION_STYLE', '0'))
                clip['motion'] = decode_motion(params.get('VIDEO_MOTIONPARAM', ''))
                clip['speed'] = float(params.get('VIDEO_USERDATA_SPEED', '1'))
            clip['transitions'] = []
            for t in c.findall('TRANSITION'):
                ta = t.attrib
                effect = ta['GUID'].split(chr(92))[-1]
                clip['transitions'].append({
                    # the model calls PowerDirector's plain video fade "fade"; anything else keeps its own name
                    'type': ta['TYPE'], 'effect': 'fade' if effect == 'DSP_TR_Fade' else effect,
                    'start_s': int(ta['START']) / TICKS, 'stop_s': int(ta['STOP']) / TICKS,
                    'duration_s': (int(ta['STOP']) - int(ta['START'])) / TICKS,
                })
            vol = []
            for eff in c.findall('EFFECT'):
                if eff.attrib.get('GUID', '').upper().endswith('DSP_AU_VOLUMEADJ'):
                    for p in eff.findall('PARAM'):
                        vol = [{'t_s': int(l.attrib['TIME']) / TICKS, 'v': float(l.attrib['VALUE'])} for l in p.findall('LINEAR')]
            if vol:
                clip['volume_keyframes'] = vol
            fa = c.find('AUDIO_FADE_ATTR')
            if fa is not None:
                clip['audio_fades'] = {p.attrib['TYPE'].lower(): int(p.attrib['DURATION']) / TICKS for p in fa.findall('PARAM')}
            clips.append(clip)
        tracks.append({'id': int(tr.attrib['ID']), 'type': tr.attrib['TYPE'], 'clips': clips})

    model = {
        'source_file': pds_path, 'author': info.get('AUTHOR'), 'created': info.get('CREATEDATE'),
        'aspect_ratio': info.get('ASPECTRATIO'), 'fps': fps,
        'duration_s': int(playable.find('Duration').text) / TICKS,
        'media': list(media.values()), 'tracks': [t for t in tracks if t['clips']],
    }
    with open(out_path, 'w', encoding='utf-8') as f:
        json.dump(model, f, indent=1)
    # summary
    print('fps', fps, 'duration', model['duration_s'])
    for t in model['tracks']:
        print('track', t['id'], t['type'], len(t['clips']), 'clips')
    print('wrote', out_path)

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
