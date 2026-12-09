import unittest
from app import classify, gadf, sample

class GAFTests(unittest.TestCase):
    def test_shape(self):
        matrix=gadf([0,1,2])
        self.assertEqual((len(matrix),len(matrix[0])),(3,3))
    def test_range(self):
        self.assertTrue(all(-1<=x<=1 for row in gadf([0,1,2,-1]) for x in row))
    def test_diagonal(self):
        matrix=gadf([2,4,1])
        self.assertTrue(all(abs(matrix[i][i])<1e-12 for i in range(len(matrix))))
    def test_sample_length(self):
        self.assertEqual(len(sample('Outer race')),12000)

    def test_synthetic_sample_classification(self):
        multipliers={'Outer race':3.05,'Inner race':4.95,'Ball':1.99}
        for kind in ('Normal','Outer race','Inner race','Ball'):
            with self.subTest(kind=kind):
                self.assertEqual(classify(sample(kind),12000,1750,multipliers)['prediction'],kind)

if __name__=='__main__': unittest.main()
