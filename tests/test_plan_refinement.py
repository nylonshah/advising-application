"""Independent expectations for conversational edits, not model wording."""
import copy
import json
import unittest
from unittest.mock import patch

from advising.catalog import Catalog
from advising.chat_planner import AdvisorTools, chat, validate_proposal
from advising.demo import example_state


class PlanRefinementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog()

    def setUp(self):
        self.state = example_state()
        self.state.update(revision=7, profile_configured=True)
        self.plans = [self.saved(12, ['CSCI-B 455', 'CSCI-B 365'])]

    def saved(self, identifier, codes):
        courses = self.catalog.courses(self.state['program_id'])
        return dict(id=identifier, name='Spring draft', snapshot=copy.deepcopy(self.state),
                    result=dict(courses=[copy.deepcopy(courses[c]) for c in codes]))

    def tools(self, plans=None, history=None, plan_id=None):
        tools = AdvisorTools(self.catalog, self.state, self.plans if plans is None else plans, [])
        tools.select_base(history or [], plan_id)
        tools.edit_mode = bool(tools.base)
        return tools

    @staticmethod
    def reply(name, args):
        return dict(role='assistant', content=None, tool_calls=[dict(id='edit', type='function',
                    function=dict(name=name, arguments=json.dumps(args)))])

    def test_adding_one_course_preserves_every_existing_course(self):
        before = copy.deepcopy(self.plans)
        tools = self.tools()
        result = tools.call('revise_plan', dict(add=['CSCI-B 461'], explanation='Add database concepts.'))
        self.assertEqual(result['courses'], ['CSCI-B 455', 'CSCI-B 365', 'CSCI-B 461'])
        self.assertEqual(tools.proposal['changes']['plan_id'], 12)
        self.assertEqual(result['verified_plan']['credits'], 9)
        self.assertEqual(result['verified_plan']['changes']['added'], ['CSCI-B 461'])
        self.assertEqual(result['verified_plan']['changes']['removed'], [])
        self.assertEqual(result['verified_plan']['changes']['previous_credits'], 6)
        self.assertEqual(self.plans, before)

    def test_swap_has_exact_removed_added_and_kept_courses(self):
        result = self.tools().call('revise_plan', dict(remove=['CSCI-B 365'], add=['CSCI-B 461'], explanation='Swap the elective.'))
        self.assertEqual(result['courses'], ['CSCI-B 455', 'CSCI-B 461'])
        diff = result['verified_plan']['changes']
        self.assertEqual(diff['added'], ['CSCI-B 461'])
        self.assertEqual(diff['removed'], ['CSCI-B 365'])
        self.assertEqual(diff['kept'], ['CSCI-B 455'])

    def test_invalid_edits_cannot_leave_an_earlier_proposal_ready(self):
        for change in [dict(add=['CSCI-B 455']), dict(remove=['CSCI-B 403']),
                       dict(add=['CSCI-B 461', 'CSCI-B 461']), dict(add='CSCI-B 461'),
                       dict(add=['CSCI-B 461'], remove=['CSCI-B 461']), dict(add=['FAKE-Z 999']),
                       dict(remove=['CSCI-B 455', 'CSCI-B 365', 'CSCI-B 461'])]:
            tools = self.tools()
            tools.call('revise_plan', dict(add=['CSCI-B 461'], explanation='Valid first draft.'))
            with self.subTest(change=change), self.assertRaises(ValueError):
                tools.call('revise_plan', dict(change, explanation='Invalid follow-up.'))
            self.assertIsNone(tools.proposal)

    def test_credit_cap_is_not_raised_to_fit_an_addition(self):
        self.state['preferences'].update(min_credits=6, max_credits=6)
        with self.assertRaisesRegex(ValueError, 'maximum credit'):
            self.tools().call('revise_plan', dict(add=['CSCI-B 461'], explanation='Too many credits.'))
        self.assertEqual(self.state['preferences']['max_credits'], 6)

    def test_multiple_matching_saved_plans_require_a_choice(self):
        tools = self.tools(plans=self.plans+[self.saved(13, ['CSCI-B 401'])])
        self.assertIsNone(tools.base)
        with self.assertRaisesRegex(ValueError, 'Choose which'):
            tools.call('revise_plan', dict(add=['CSCI-B 461'], explanation='Ambiguous plan.'))
        tools.select_base([], 13)
        self.assertEqual(tools.base['course_codes'], ['CSCI-B 401'])

    def test_explicit_plan_must_match_current_profile_and_ownership(self):
        for identifier in [False, '12', 999]:
            with self.subTest(identifier=identifier), self.assertRaises(ValueError):
                self.tools(plan_id=identifier)
        self.plans[0]['snapshot']['program_id'] = 'iub-cs-ds-2024-2025'
        with self.assertRaises(ValueError):
            self.tools(plan_id=12)
        proposal = dict(changes=dict(course_codes=['CSCI-B 461'], plan_id=12, explanation='Wrong profile.'))
        with self.assertRaises(ValueError):
            validate_proposal(self.catalog, self.state, proposal, self.plans)

    def test_fresh_unsaved_draft_is_used_for_follow_up(self):
        tools = self.tools()
        tools.call('revise_plan', dict(add=['CSCI-B 461'], explanation='First version.'))
        history = [dict(id=31, applied=False, question='Add a database course.', response=dict(proposal=tools.proposal))]
        next_tools = self.tools(history=history)
        result = next_tools.call('revise_plan', dict(remove=['CSCI-B 365'], explanation='Reduce the load.'))
        self.assertEqual(result['courses'], ['CSCI-B 455', 'CSCI-B 461'])
        self.assertEqual(next_tools.proposal['changes']['plan_id'], 12)

    def test_applied_or_stale_draft_is_not_revived(self):
        proposal = dict(revision=6, changes=dict(course_codes=['CSCI-B 461'], explanation='Old version.'))
        for applied in [False, True]:
            tools = self.tools(history=[dict(applied=applied, response=dict(proposal=proposal))])
            self.assertEqual(tools.base['origin'], 'saved plan')
            self.assertEqual(tools.base['course_codes'], ['CSCI-B 455', 'CSCI-B 365'])

    def test_unsaved_preference_changes_survive_course_refinement(self):
        proposal = dict(revision=7, changes=dict(course_codes=['CSCI-B 455', 'CSCI-B 365'],
                        min_credits=6, max_credits=9, term='Fall 2027', explanation='Later semester.'))
        history = [dict(applied=False, response=dict(proposal=proposal))]
        result = self.tools(plans=[], history=history).call('revise_plan', dict(add=['CSCI-B 461'], explanation='Add a course.'))
        self.assertEqual(result['preferences']['term'], 'Fall 2027')
        self.assertEqual(result['preferences']['max_credits'], 9)
        self.assertIsNone(self.tools(plans=[], history=history).base['plan_id'])

    def test_two_edits_in_one_turn_preserve_the_previous_addition(self):
        tools = self.tools()
        tools.call('revise_plan', dict(add=['CSCI-B 461'], explanation='Add databases.'))
        result = tools.call('revise_plan', dict(remove=['CSCI-B 365'], explanation='Then remove data mining.'))
        self.assertEqual(result['courses'], ['CSCI-B 455', 'CSCI-B 461'])

    def test_existing_plan_cannot_be_rebuilt_as_only_the_addition(self):
        tools = self.tools()
        with self.assertRaisesRegex(ValueError, 'revise_plan'):
            tools.call('propose_changes', dict(course_codes=['CSCI-B 461'], explanation='Drop everything accidentally.'))
        self.assertIsNone(tools.proposal)

    def test_tool_loop_uses_saved_context_and_returns_full_change_preview(self):
        responses = [self.reply('revise_plan', dict(add=['CSCI-B 461'], explanation='Add a database elective.')),
                     dict(content='Review the database elective addition below; your other courses are kept.')]
        with patch('advising.chat_planner.request_model', side_effect=responses) as model:
            result = chat(self.catalog, self.state, 'Add a database course to my plan.', [], self.plans, [], lambda: True)
        initial = model.call_args_list[0].args[0][0]['content']
        self.assertIn('"active_plan":', initial)
        self.assertNotIn('checked_semester_options', initial)
        self.assertEqual(result['proposal']['summary']['credits'], 9)
        self.assertEqual(result['proposal']['changes']['course_codes'], ['CSCI-B 455', 'CSCI-B 365', 'CSCI-B 461'])

    def test_ambiguous_edit_cannot_silently_create_a_replacement(self):
        plans=self.plans+[self.saved(13,['CSCI-B 401'])]
        responses=[self.reply('propose_changes',dict(course_codes=['CSCI-B 461'],explanation='Only the addition.')),
                   dict(content='Which saved plan would you like to revise?')]
        with patch('advising.chat_planner.request_model',side_effect=responses):
            result=chat(self.catalog,self.state,'Add a database course to my plan.',[],plans,[],lambda:True)
        self.assertIsNone(result['proposal'])
        self.assertIn('unchanged',result['notice'])

    def test_changed_credit_preference_is_part_of_the_review(self):
        result=self.tools().call('revise_plan',dict(max_credits=18,explanation='Increase the allowed maximum.'))
        self.assertEqual(result['verified_plan']['credit_target'],dict(before=[12,15],after=[12,18]))

    def test_elective_search_uses_topics_and_omits_current_plan_courses(self):
        result=self.tools().call('search_courses',dict(query='data science elective'))
        codes={c['code'] for c in result['courses']}
        self.assertIn('CSCI-B 461',codes)
        self.assertNotIn('CSCI-B 365',codes)
        self.assertNotIn('CSCI-B 455',codes)
        included=self.tools().call('search_courses',dict(query='data science',include_recorded=True))
        self.assertIn('CSCI-B 365',{c['code'] for c in included['courses']})

    def test_compact_course_search_and_history_flags(self):
        tools=self.tools()
        course=tools.call('search_courses',dict(query='B461'))['courses'][0]
        self.assertEqual(course['code'],'CSCI-B 461')
        self.assertFalse(course['in_current_plan'])
        self.assertTrue(tools.call('get_course',dict(code='CSCI-C 200'))['recorded'])
        self.assertTrue(tools.call('get_course',dict(code='CSCI-B 365'))['in_current_plan'])

    def test_explicit_new_plan_is_not_mislabeled_as_a_revision(self):
        responses = [self.reply('propose_changes', dict(course_codes=['CSCI-B 401'], explanation='A separate new plan.')),
                     dict(content='Review this separate draft.')]
        with patch('advising.chat_planner.request_model', side_effect=responses):
            result = chat(self.catalog, self.state, 'Create a new plan from scratch.', [], self.plans, [], lambda: True)
        self.assertEqual(result['proposal']['summary']['changes']['kind'], 'new')
        self.assertNotIn('plan_id', result['proposal']['changes'])


if __name__ == '__main__':
    unittest.main()
