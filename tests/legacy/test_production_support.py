import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'))
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'scripts'/'legacy'))
from agent_translation import source_hash,validate_record
from sync_selfmade import ensure_link


class ProductionSupportTests(unittest.TestCase):
    def test_direct_source_and_preserved_original(self):
        unit={'id':'copyright','source':'Copyright © Author. All rights reserved.'}
        record={'id':unit['id'],'source':unit['source'],'source_sha256':source_hash(unit['source']),
                'translation':unit['source'],'producer':'codex_current_assistant','reviewed':True,'action':'preserve_original'}
        validate_record(record,unit)
        with self.assertRaises(ValueError):validate_record({**record,'translation':'版权归作者。'},unit)
        with self.assertRaises(ValueError):validate_record({**record,'source_sha256':'wrong'},unit)
        with self.assertRaises(ValueError):validate_record({**record,'producer':'Qwen'},unit)

    def test_link_idempotent_and_refuses_regular_file(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);target=root/'book.epub';target.touch();directory=root/'collection'
            self.assertEqual(ensure_link(target,directory,apply=True)['status'],'created')
            self.assertTrue((directory/'book.epub').is_symlink())
            self.assertEqual(ensure_link(target,directory,apply=True)['status'],'unchanged')
            (directory/'collision.epub').touch()
            with self.assertRaises(FileExistsError):ensure_link(target,directory,'collision.epub',True)

    def test_invalid_link_name_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            target=Path(folder)/'book.epub';target.touch()
            with self.assertRaises(ValueError):ensure_link(target,Path(folder)/'collection','../outside.epub',True)


if __name__=='__main__':unittest.main()
