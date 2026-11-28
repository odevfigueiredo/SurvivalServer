from pathlib import Path
from tempfile import TemporaryDirectory
import importlib.util
import unittest
from unittest.mock import patch
spec=importlib.util.spec_from_file_location('collector',Path(__file__).resolve().parents[1]/'system/collector.py'); collector=importlib.util.module_from_spec(spec);spec.loader.exec_module(collector)
class CatalogTests(unittest.TestCase):
 def test_nested_and_partial(self):
  with TemporaryDirectory() as t:
   root=Path(t).resolve()/'Enciclopédias';root.mkdir();sub=root/'Wiktionary'/'Português';sub.mkdir(parents=True)
   (sub/'teste.ZIM').write_bytes(b'x'*128);(root/'a.zim.part').write_bytes(b'x'*128);(root/'vazio.zim').touch();(root/'other.txt').write_bytes(b'x'*128)
   d=collector.zim_catalog(root);self.assertEqual(d['state'],'ok');self.assertEqual(len(d['items']),1);self.assertEqual(d['items'][0]['folder'],'Wiktionary/Português');self.assertEqual(d['bytes'],128)
 def test_symlink(self):
  with TemporaryDirectory() as t:
   root=Path(t).resolve();real=root/'real.zim';real.write_bytes(b'x'*128)
   try:(root/'link.zim').symlink_to(real)
   except OSError:self.skipTest('Criação de link indisponível')
   self.assertEqual([item['name'] for item in collector.zim_catalog(root)['items']],['real.zim'])
 def test_invalid_mount(self):
  with patch.object(collector, 'EXPECTED_UUID', 'fixture'), patch.object(collector, 'command', return_value='outro'):
   self.assertFalse(collector.mounted())
 def test_walk_limit(self):
  with TemporaryDirectory() as t:
   root=Path(t).resolve()
   for index in range(5): (root/f'{index}.zim').write_bytes(b'x'*128)
   catalog=collector.zim_catalog(root, walk_limit=2)
   self.assertEqual(len(catalog['items']),2)
   self.assertTrue(catalog['truncated'])
 def test_missing_and_empty(self):
  with TemporaryDirectory() as t:
   root=Path(t).resolve()/'missing';self.assertEqual(collector.zim_catalog(root)['state'],'unavailable');root.mkdir();self.assertEqual(collector.zim_catalog(root)['items'],[])
 def test_bound(self):
  with TemporaryDirectory() as t:
   root=Path(t).resolve();(root/'1.zim').write_bytes(b'x'*80);(root/'2.zim').write_bytes(b'x'*80);self.assertTrue(collector.zim_catalog(root,limit=1)['truncated'])
if __name__=='__main__':unittest.main()
