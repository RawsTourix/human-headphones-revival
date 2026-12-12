"""Cross-check Android resources, direct DEX operands and the Retrofit annotation."""
import sys
from pathlib import Path
from zipfile import ZipFile
from loguru import logger
from androguard.core.apk import APK
from androguard.core.dex import DEX

logger.remove()


def check(apk_path, root):
    apk = APK(apk_path)
    app = apk.get_package()
    print(apk.get_androidversion_code())
    res = apk.get_android_resources()
    fields = (Path(root) / (app + '.R$string.txt')).read_text().splitlines()
    targets = {'blend', 'blend_mode', 'blend_mode_instructions', 'ambient_sound_amplification',
               'noise_cancellation', 'fade_switch_noise_cancellation', 'preference_file_key'}
    listings = {f.name: f.read_text() for f in Path(root).glob('*.txt') if '.R$' not in f.name}
    with ZipFile(apk_path) as z:
        xml = {k: z.read(k) for k in z.namelist() if k.endswith('.xml')}
        for line in fields:
            if not line.startswith('F ') or line.split()[1] not in targets:
                continue
            _, name, _, number = line.split()
            rid = int(number)
            assert res.get_resource_xml_name(rid).endswith('/' + name)
            refs = [k for k, v in listings.items() if number in v or '->'+name+' I' in v]
            layouts = [k for k, v in xml.items() if rid.to_bytes(4, 'little') in v]
            print(name, hex(rid), refs, layouts)
            if name == 'preference_file_key':
                print(res.get_resolved_res_configs(rid)[0][1])
        if apk.get_androidversion_code() == '653605':
            dex = DEX(z.read('classes2.dex'))
            cls = dex.get_class('Lcom/human/sound/data/api/OTARemoteService;')
            for m in cls.annotations_directory_item.get_method_annotations():
                items = dex.CM.get_annotation_set_item(m.get_annotations_off())
                for item in items.get_annotation_off_item():
                    ann = item.get_annotation_item().get_annotation()
                    if dex.get_cm_type(ann.get_type_idx()) == 'Lretrofit2/http/POST;':
                        print('POST', ann.get_elements()[0].get_value().get_value())


if __name__ == '__main__':
    check(*sys.argv[1:])
