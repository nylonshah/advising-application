import copy
import unittest

from advising.catalog import Catalog
from advising.engine import evaluate, recommend, validate_history
from advising.pathways import prerequisite_check


def course(code,grade='A',credits=3,term='Fall 2026',**extra):
    return dict(dict(code=code,grade=grade,credits=credits,status='completed',term=term,origin='iu',campus='bloomington'),**extra)


class IUBPathwayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.c=Catalog()

    def program(self,school,title,year='2026-2027'):
        return next(p for p in self.c.programs.values() if p.get('school')==school and p['title']==title and p['year']==year)

    def gened(self,rows,year='2026-2027'):
        p=self.program('Kelley','Finance',year)
        return {r['id']:r for r in evaluate(self.c,p['id'],rows)['gened']['requirements']}

    def test_all_primary_majors_are_scoped_to_each_cohort(self):
        for year in ['2024-2025','2025-2026','2026-2027']:
            for school in ['Kelley',"O'Neill"]:
                programs=[p for p in self.c.programs.values() if p.get('school')==school and p['year']==year]
                self.assertEqual(len(programs),12)
                self.assertTrue(all(any(not r.get('review_required') for r in p['requirements']) for p in programs))

    def test_every_program_has_valid_sources_and_evaluates(self):
        for p in self.c.programs.values():
            a=evaluate(self.c,p['id'],[])
            self.assertEqual(a['gened']['total'],7)
            self.assertFalse(a['graduation_verified'])
            self.assertTrue(all(r['source_id'] in self.c.sources for r in a['requirements']))

    def test_kelley_math_changes_in_all_three_cohorts(self):
        for year,code,expected in [('2024-2025','MATH-M 118','complete'),('2025-2026','MATH-M 118','remaining'),('2025-2026','MATH-M 211','complete'),('2026-2027','MATH-M 211','remaining'),('2026-2027','MATH-B 110','complete')]:
            p=self.program('Kelley','Finance',year)
            r=next(r for r in evaluate(self.c,p['id'],[course(code)])['requirements'] if r['title']=='I-Core prerequisite · Math for business')
            self.assertEqual(r['status'],expected)

    def test_kelley_precourse_c_minimum_and_residency(self):
        p=self.program('Kelley','Finance')
        for grade,campus,expected in [('C-','bloomington','remaining'),('C','bloomington','complete'),('C','unknown','provisional')]:
            r=next(r for r in evaluate(self.c,p['id'],[course('BUS-A 100',grade,campus=campus)])['requirements'] if 'Introductory accounting' in r['title'])
            self.assertEqual(r['status'],expected)

    def test_gened_english_requires_c_other_areas_allow_d_minus(self):
        self.assertEqual(self.gened([course('ENG-W 131','C-')])['EC']['status'],'remaining')
        self.assertEqual(self.gened([course('ENG-W 131','C')])['EC']['status'],'complete')
        self.assertEqual(self.gened([course('HIST-H 105','D-'),course('HIST-H 106','D-')])['SH']['status'],'complete')

    def test_gened_requires_actual_credit_and_course_minima(self):
        self.assertEqual(self.gened([course('HIST-H 105',credits=6)])['SH']['status'],'remaining')
        self.assertEqual(self.gened([course('HIST-H 105',credits=None),course('HIST-H 106',credits=None)])['SH']['status'],'remaining')

    def test_unknown_taken_term_is_provisional(self):
        self.assertEqual(self.gened([course('ENG-W 131',term='')])['EC']['status'],'provisional')

    def test_explicit_grade_confirmation_stays_provisional(self):
        row=course('ENG-W 131',grade='',confirmed_min_grade='C')
        self.assertEqual(self.gened([row])['EC']['status'],'provisional')
        self.assertEqual(row['grade'],'')

    def test_pass_and_external_credit_never_auto_complete_gened(self):
        for row in [course('ENG-W 131','P'),course('ENG-W 131',origin='ap_ib'),course('ENG-W 131','P',confirmed_min_grade='C')]:
            self.assertEqual(self.gened([row])['EC']['status'],'remaining')

    def test_math_pair_needs_both_courses(self):
        self.assertEqual(self.gened([course('MATH-D 116',credits=2)])['MM']['status'],'remaining')
        self.assertEqual(self.gened([course('MATH-D 116',credits=2),course('MATH-D 117',credits=2)])['MM']['status'],'complete')

    def test_math_modeling_not_reused_for_science_breadth(self):
        a=self.gened([course('MATH-M 211',credits=4)])
        self.assertEqual(a['MM']['status'],'complete')
        self.assertNotIn('MATH-M 211',a['NM']['matched'])

    def test_physics_single_course_route_is_bulletin_sensitive(self):
        for year,expected in [('2024-2025','remaining'),('2026-2027','complete')]:
            self.assertEqual(self.gened([course('PHYS-P 221',credits=5)],year)['NM']['status'],expected)

    def test_first_and_final_approval_terms_are_respected(self):
        item=next(a for a in self.c.data['gened_approvals'] if a['year']=='2026-2027' and a['first_term']=='Fall 2026')
        early=self.gened([course(item['code'],term='Summer 2026')])
        self.assertFalse(any(item['code'] in r['matched'] for r in early.values()))

    def test_residence_deduplicates_multiple_attributes(self):
        both=next(a['code'] for a in self.c.data['gened_approvals'] if a['year']=='2026-2027' and a['area']=='WC' and any(b['code']==a['code'] and b['year']==a['year'] and b['area'] in ['AH','SH'] for b in self.c.data['gened_approvals']))
        r=self.gened([course(both)])['residence']
        self.assertEqual(r['completed_credits'],3)
        self.assertEqual(r['status'],'remaining')

    def test_prerequisite_minimum_and_same_term_are_not_assumed(self):
        c=dict(prerequisite_note='P: BUS-F 370 or BUS-F 304 with a grade of C+ or higher')
        self.assertEqual(prerequisite_check(c,[course('BUS-F 370','C')],'Spring 2027')['status'],'blocked')
        self.assertEqual(prerequisite_check(c,[course('BUS-F 370','C+')],'Spring 2027')['status'],'review')
        self.assertEqual(prerequisite_check(c,[course('BUS-F 370',status='in_progress',term='Spring 2027')],'Spring 2027')['status'],'blocked')

    def test_comma_separated_prerequisite_groups_are_conjunctive(self):
        c=dict(prerequisite_note='P: SPEA- K 300, MATH-M 025 or MATH-M 118')
        self.assertEqual(prerequisite_check(c,[course('MATH-M 118')],'Spring 2027')['status'],'blocked')
        self.assertEqual(prerequisite_check(c,[course('MATH-M 118'),course('SPEA-K 300')],'Spring 2027')['status'],'review')

    def test_new_school_plans_never_recommend_recorded_courses(self):
        for school,title in [('Kelley','Finance'),("O'Neill",'Management')]:
            p=self.program(school,title)
            rows=[course('ENG-W 131',grade='',confirmed_min_grade='C')]
            result=recommend(self.c,p['id'],rows,dict(term='Spring 2027',min_credits=12,max_credits=15,excluded=[]))
            self.assertFalse(result['generation_blocked'])
            self.assertNotIn('ENG-W 131',[c['code'] for c in result['candidates']])
            self.assertTrue(all(x['credits']<=15 for x in result['plans']))
            self.assertFalse(any(c['code']=='BUS-F 370' for c in result['candidates']))

    def test_co_major_requires_matching_kelley_primary_and_year(self):
        primary=self.program('Kelley','Finance')
        co=next(p for p in self.c.data['co_majors'] if p['year']=='2026-2027')
        scoped=self.c.for_state(dict(program_id=primary['id'],co_major_id=co['id']))
        self.assertGreater(len(scoped.program(primary['id'])['requirements']),len(primary['requirements']))
        self.assertNotIn('co_major',self.c.program(primary['id']))
        with self.assertRaises(ValueError):self.c.for_state(dict(program_id=self.program("O'Neill",'Management')['id'],co_major_id=co['id']))


if __name__=='__main__':unittest.main()
