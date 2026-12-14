import tempfile
import unittest
import zipfile
from pathlib import Path
from workspace_export_audit import audit, compare_csv, inventory, main

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.a = self.root / 'source'; self.a.mkdir()
        self.b = self.root / 'target'; self.b.mkdir()
    def write(self, name, a, b):
        (self.a / name).write_bytes(a); (self.b / name).write_bytes(b)
    def test_order_independent(self):
        self.write('x.csv', b'id,name\n1,A\n2,B\n', b'name,id\nB,2\nA,1\n')
        self.assertTrue(audit(self.a,self.b)['pass'])
    def test_duplicate_loss(self):
        self.assertEqual(compare_csv(b'id\n1\n1\n', b'id\n1\n')['missing_rows_on_common_columns'],1)
    def test_columns(self):
        r=compare_csv(b'id,name\n1,A\n',b'id\n1\n'); self.assertEqual(r['missing_columns'],['name']); self.assertFalse(r['equivalent'])
    def test_disjoint_columns(self):
        self.assertIsNone(compare_csv(b'a\n1\n',b'b\n1\n')['missing_rows_on_common_columns'])
    def test_changed_data(self):
        self.write('x.csv',b'id\n1\n',b'id\n2\n'); self.assertFalse(audit(self.a,self.b)['pass'])
    def test_malformed(self):
        self.write('x.csv',b'id,id\n1,2\n',b'id\n1\n'); self.assertEqual(audit(self.a,self.b)['files'][0]['status'],'unverified')
    def test_missing(self):
        (self.a/'x.txt').write_text('x'); self.assertEqual(audit(self.a,self.b)['summary'],{'missing':1})
    def test_added(self):
        (self.b/'x.txt').write_text('x'); self.assertEqual(audit(self.a,self.b)['summary'],{'added':1})
    def test_binary(self):
        self.write('x.bin',b'\x00',b'\x00'); self.assertTrue(audit(self.a,self.b)['pass'])
    def test_empty(self):
        self.assertFalse(audit(self.a,self.b)['pass'])
    def test_zip(self):
        (self.a/'x.csv').write_text('id\n1\n'); z=self.root/'x.zip'
        with zipfile.ZipFile(z,'w') as f: f.writestr('x.csv','id\n1\n')
        self.assertTrue(audit(self.a,z)['pass'])
    def test_zip_traversal(self):
        z=self.root/'x.zip'
        with zipfile.ZipFile(z,'w') as f: f.writestr('../outside','x')
        with self.assertRaises(ValueError): inventory(z)
    def test_symlink(self):
        (self.a/'link').symlink_to(self.b, target_is_directory=True)
        with self.assertRaises(ValueError): inventory(self.a)
    def test_output_no_overwrite(self):
        p=self.root/'report.json'; p.write_text('keep')
        self.assertEqual(main([str(self.a),str(self.b),'--output',str(p)]),2); self.assertEqual(p.read_text(),'keep')
    def test_bom_and_multiline(self):
        self.assertTrue(compare_csv('\ufeffid,note\n1,"a\nb"\n'.encode(),b'note,id\n"a\nb",1\n')['equivalent'])

if __name__=='__main__': unittest.main()
