import unittest
from cognitive import rank

class CognitiveTests(unittest.TestCase):
    def test_relevance_and_punctuation(self):
        rows = [{"id":"a","title":"Unrelated","content":"weather"},
                {"id":"b","title":"Renko geometry","content":"integer lattice"}]
        self.assertEqual(rank(rows,"RENKO, geometry!")[0]["id"],"b")
    def test_empty_and_ties(self):
        rows = [{"id":"b","title":"x","content":""},{"id":"a","title":"x","content":""}]
        self.assertEqual([r["id"] for r in rank(rows,"")],["a","b"])
        self.assertEqual(rank([], "x"),[])
if __name__ == "__main__":
    unittest.main()
