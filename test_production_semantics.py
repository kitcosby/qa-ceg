import importlib.util
from pathlib import Path
import unittest
import tempfile

P = Path(__file__).with_name('ceg.py')
spec = importlib.util.spec_from_file_location('candidate_ceg', P)
ceg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ceg)


class CandidateSemanticsTests(unittest.TestCase):
    # Scope: every graph in ceg/. The BibleApp eight were brought under
    # the constraint discipline in the production round of 2026-12-04 and
    # the legacy graphs of the other projects (forum, lampy-installer,
    # mcp-gateway-pr33, profile, r-theory-rewrite) in the discipline
    # round later the same day, so the directory-wide check stands.

    def test_all_graphs_parse_and_all_inputs_are_constrained(self):
        for path in sorted((P.parent / 'ceg').glob('*.ceg')):
            with self.subTest(graph=path.name):
                g = ceg.parse(path)
                self.assertTrue(g.inputs)
                self.assertTrue(g.requirements)
                self.assertTrue(g.constraints)
                covered = set()
                for kind, operands in g.constraints:
                    if kind == 'M':
                        covered.add(operands[0])
                    else:
                        for operand in operands:
                            covered.add(operand if isinstance(operand, str) else operand[0])
                self.assertEqual(set(g.inputs) - covered, set())

    def test_named_state_at_index_zero_is_active_for_categorical_predicates(self):
        source = """[PAGE]
root split
[INPUTS]
c0 = page : index | book | chapter
[CONSTRAINTS]
O(c0=index,c0=book,c0=chapter)
[SUCCESS]
e1 = index branch
e1 <= c0=index
e2 = book branch
e2 <= c0=book
[FAIL]
f1 = chapter branch
f1 <= c0=chapter
[REQUIREMENTS]
REQ-1 : root branch -> e1, e2, f1
"""
        with tempfile.NamedTemporaryFile('w', suffix='.ceg') as tmp:
            tmp.write(source)
            tmp.flush()
            g = ceg.parse(tmp.name)
        self.assertTrue(ceg.combo_ok(g, {'c0': 0}))
        self.assertEqual(ceg.evaluate(g, {'c0': 0})['SUCCESS'], ['e1'])
        self.assertEqual(ceg.evaluate(g, {'c0': 1})['SUCCESS'], ['e2'])
        self.assertEqual(ceg.evaluate(g, {'c0': 2})['FAIL'], ['f1'])

    def test_state_qualified_implication_handles_zero_index_trigger(self):
        source = """[PAGE]
conditional domain
[INPUTS]
c0 = edge : first | middle | last
c1 = reference : no | yes
[CONSTRAINTS]
O(c0=first,c0=middle,c0=last)
O(c1=no,c1=yes)
R(c0=first|middle|last,c1=yes)
[SUCCESS]
e1 = valid edge
e1 <= c0=first AND c1=yes
[FAIL]
f1 = invalid reference
f1 <= c1=no
[REQUIREMENTS]
REQ-1 : valid edge -> e1, f1
        """
        with tempfile.NamedTemporaryFile('w', suffix='.ceg') as tmp:
            tmp.write(source)
            tmp.flush()
            g = ceg.parse(tmp.name)
        self.assertFalse(ceg.combo_ok(g, {'c0': 0, 'c1': 0}))
        self.assertTrue(ceg.combo_ok(g, {'c0': 0, 'c1': 1}))

    def test_legacy_bare_operand_keeps_compatibility_semantics(self):
        self.assertFalse(ceg.active({'c0': 0}, 'c0'))
        self.assertTrue(ceg.active({'c0': 1}, 'c0'))

    def test_source_backed_account_masks_suppress_only_later_failures(self):
        account = ceg.parse(P.parent / 'ceg' / 'bible-project-account.ceg')
        # /login: CSRF is checked before credentials.
        login = {'c0': 1, 'c16': 0, 'c17': 1, 'c26': 0, 'c27': 0, 'c28': 0}
        login_fail = ceg.evaluate(account, login)['FAIL']
        self.assertIn('f11', login_fail)
        self.assertNotIn('f10', login_fail)
        # /signup: CSRF is checked before password policy.
        signup = {'c0': 0, 'c16': 0, 'c17': 0, 'c26': 0, 'c27': 0, 'c28': 0}
        signup_fail = ceg.evaluate(account, signup)['FAIL']
        self.assertIn('f11', signup_fail)
        self.assertNotIn('f12', signup_fail)
        # POST /translations: authentication is checked before CSRF.
        translations = {'c0': 3, 'c16': 0, 'c17': 0, 'c26': 0, 'c27': 0, 'c28': 1}
        translations_fail = ceg.evaluate(account, translations)['FAIL']
        self.assertIn('f13', translations_fail)
        self.assertNotIn('f14', translations_fail)

    def test_source_backed_choice_mask_suppresses_csrf_after_auth_failure(self):
        verse = ceg.parse(P.parent / 'ceg' / 'bible-project-verse.ceg')
        combo = {'c0': 1, 'c1': 1, 'c2': 1, 'c3': 1, 'c4': 0, 'c5': 0, 'c6': 0, 'c18': 0}
        failures = ceg.evaluate(verse, combo)['FAIL']
        self.assertIn('f15', failures)
        self.assertNotIn('f16', failures)

    def test_state_qualified_effect_mask_can_trigger_on_state_zero(self):
        source = """[PAGE]
mask test
[INPUTS]
c1 = state : none | invalid
[CONSTRAINTS]
M(c1=none,f1)
[SUCCESS]
e1 = success
e1 <= c1=none
[FAIL]
f1 = masked failure
f1 <= c1=none
f2 = unrelated failure
f2 <= c1=none
[REQUIREMENTS]
REQ-1 : test mask -> e1, f1, f2
"""
        with tempfile.NamedTemporaryFile('w', suffix='.ceg') as tmp:
            tmp.write(source)
            tmp.flush()
            g = ceg.parse(tmp.name)
        result = ceg.evaluate(g, {'c1': 0})
        self.assertEqual(result['SUCCESS'], ['e1'])
        self.assertEqual(result['FAIL'], ['f2'])

    def test_mask_must_target_declared_fail_effect(self):
        source = """[PAGE]
invalid mask
[INPUTS]
c1 = state : no | yes
[CONSTRAINTS]
M(c1=no,e1)
[SUCCESS]
e1 = success
e1 <= c1=no
[FAIL]
f1 = fail
f1 <= c1=yes
[REQUIREMENTS]
REQ-1 : invalid -> e1, f1
"""
        with tempfile.NamedTemporaryFile('w', suffix='.ceg') as tmp:
            tmp.write(source)
            tmp.flush()
            with self.assertRaisesRegex(ValueError, 'must name a declared FAIL effect'):
                ceg.parse(tmp.name)


    def test_root_split_names_all_four_page_states(self):
        g = ceg.parse(P.parent / 'ceg' / 'bible-project.ceg')
        root_o = [op for kind, ops in g.constraints if kind == 'O' for op in ops
                  if not isinstance(op, str) and op[0] == 'c0']
        self.assertEqual({state for _, states in root_o for state in states},
                         {'index', 'books', 'book', 'chapter'})

    def test_state_qualified_I_accepts_state_zero(self):
        source = """[PAGE]
state-zero I
[INPUTS]
c0 = page : index | books
[CONSTRAINTS]
I(c0=index,c0=books)
[SUCCESS]
e1 = index branch
e1 <= c0=index
[FAIL]
f1 = books branch
f1 <= c0=books
[REQUIREMENTS]
REQ-1 : either branch -> e1, f1
"""
        with tempfile.NamedTemporaryFile('w', suffix='.ceg') as tmp:
            tmp.write(source); tmp.flush(); g = ceg.parse(tmp.name)
        self.assertTrue(ceg.combo_ok(g, {'c0': 0}))
        self.assertTrue(ceg.combo_ok(g, {'c0': 1}))

    def test_interlinear_edge_domain_is_exactly_valid_visible(self):
        g = ceg.parse(P.parent / 'ceg' / 'bible-project-interlinear.ceg')
        statuses = g.inputs['c1']['states']
        edges = g.inputs['c14']['states']
        accepted = set()
        for status_i, status in enumerate(statuses):
            for edge_i, edge in enumerate(edges):
                combo = {'c1': status_i, 'c13': 0, 'c14': edge_i}
                if ceg.combo_ok(g, combo):
                    accepted.add((status, edge))
        self.assertEqual(accepted, {
            ('invalid', 'not_applicable'),
            ('visible', 'first'),
            ('visible', 'middle'),
            ('visible', 'last'),
        })
        # The hidden ref_status was retired 2026-12-04 (Kit's ruling removing
        # the hidden-verse feature); it must not exist as a state at all.
        self.assertNotIn('hidden', statuses)
        invalid = {'c1': statuses.index('invalid'), 'c13': 0,
                   'c14': edges.index('not_applicable')}
        self.assertIn('f9', ceg.evaluate(g, invalid)['FAIL'])


if __name__ == '__main__':
    unittest.main()
