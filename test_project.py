import random, unittest
from campaign import library,merge
class Tests(unittest.TestCase):
    def test_oracle_and_defects(self):
        l=library(); enc=lambda a,b,c,d:a|(b<<5)|(c<<10)|(d<<15)
        for fields,mask in [((10,10,10,10),0),((31,24,10,10),1),((10,10,0,31),2),((10,0,28,10),4),((0,10,10,0),8)]:
            x=enc(*fields);r=l.evaluate(x);self.assertEqual(r.bugs,mask);self.assertEqual(r.expected,l.reference(x));self.assertEqual(r.actual!=r.expected,bool(mask))
        rng=random.Random(9)
        for _ in range(10000):
            x=rng.randrange(1<<20);r=l.evaluate(x);self.assertEqual(r.expected,l.reference(x));self.assertEqual(r.actual!=r.expected,bool(r.bugs));self.assertLessEqual(r.coverage.bit_count(),8)
    def test_merge(self):
        a=[0]*40;b=a.copy();a[0]=7;b[1]=11
        m,bugs,r=merge([(1,1,a),(2,4,b)]);self.assertEqual((m,bugs,r[:2]),(3,5,[7,11]))
if __name__=='__main__':unittest.main(verbosity=2)
