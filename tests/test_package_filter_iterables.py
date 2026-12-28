import tempfile
import unittest
from pathlib import Path
from pdm.backend.utils import find_packages_iter

class PatternIterableTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        for name in ("pkg_a","pkg_b","pkg_c","pkg_a/child","other"):
            p=self.root/name;p.mkdir(parents=True,exist_ok=True)
            (p/"__init__.py").write_text("")
        (self.root/"ordinary").mkdir()
    def packages(self,**kwargs):
        return sorted(find_packages_iter(where=str(self.root),src=str(self.root),**kwargs))
    def test_single_use_include_matches_every_package(self):
        self.assertEqual(self.packages(include=iter(["pkg*"])),["pkg_a","pkg_a.child","pkg_b","pkg_c"])
    def test_single_use_exclude_matches_every_package(self):
        self.assertEqual(self.packages(exclude=iter(["pkg*"])),["other"])
    def test_multiple_generator_filters_match_lists(self):
        include=["pkg*","other"]
        exclude=["*.child","pkg_b"]
        self.assertEqual(self.packages(include=iter(include),exclude=iter(exclude)),
                         self.packages(include=include,exclude=exclude))
    def test_list_tuple_controls(self):
        expected=["other","pkg_a","pkg_c"]
        self.assertEqual(self.packages(include=["pkg*","other"],exclude=["*.child","pkg_b"]),expected)
        self.assertEqual(self.packages(include=("pkg*","other"),exclude=("*.child","pkg_b")),expected)
    def test_nested_packages_survive_excluded_parent_and_empty_patterns(self):
        self.assertEqual(self.packages(exclude=["pkg_a"]),["other","pkg_a.child","pkg_b","pkg_c"])
        self.assertEqual(self.packages(include=[]),[])
        self.assertEqual(self.packages(exclude=[]),["other","pkg_a","pkg_a.child","pkg_b","pkg_c"])
if __name__=="__main__": unittest.main(verbosity=2)
