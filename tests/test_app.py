import os
import re
import tempfile
import unittest
from datetime import timedelta

from app import app, duration
from studyflow import clock


class WebAppTests(unittest.TestCase):
    """Drives the real pages through Flask's test client, like a browser would."""

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        os.environ["STUDYFLOW_DATA"] = os.path.join(self.folder.name, "data.json")
        self.client = app.test_client()

    def tearDown(self):
        del os.environ["STUDYFLOW_DATA"]
        self.folder.cleanup()

    def add_course(self):
        response = self.client.post("/courses", data={"code": "BIT223", "name": "OOP I"})
        return response.headers["Location"]  # e.g. /courses/ab12cd34

    def test_grade_tracking_flow(self):
        course_url = self.add_course()
        self.client.post(course_url + "/assessments", data={
            "kind": "Exam", "title": "Midterm", "date": "2026-12-01",  # already sat
            "start": "09:00", "end": "11:00", "weight": "30", "estimated_hours": "10"})
        page = self.client.get(course_url).get_data(as_text=True)
        self.assertIn("Midterm", page)
        self.assertIn("nothing graded yet", page)

        score_form = re.search(r'action="([^"]+/score)"', page).group(1)
        self.client.post(score_form, data={"score": "45", "out_of": "50"})
        page = self.client.get(course_url).get_data(as_text=True)
        self.assertIn("90.0%", page)

    def test_bad_input_shows_message_and_saves_nothing(self):
        course_url = self.add_course()
        response = self.client.post(course_url + "/assessments", data={
            "kind": "GradedAssignment", "title": "Essay", "date": "2026-12-20",
            "weight": "150", "estimated_hours": "5"},
            headers={"Referer": course_url}, follow_redirects=True)
        page = response.get_data(as_text=True)
        self.assertIn("Weight cannot be more than 100.", page)
        self.assertIn("No assessments yet.", page)

    def test_schedule_flow(self):
        self.client.post("/schedule/slots", data={
            "kind": "ClassSession", "name": "BIT223", "day": "0",
            "start": "09:00", "end": "11:00"})
        course_url = self.add_course()
        due = (clock.today() + timedelta(days=3)).isoformat()
        self.client.post(course_url + "/assessments", data={
            "kind": "GradedAssignment", "title": "Essay", "date": due,
            "weight": "20", "estimated_hours": "4"})
        page = self.client.get("/schedule").get_data(as_text=True)
        self.assertIn("BIT223 class", page)                # the timetable
        page = self.client.get("/upcoming").get_data(as_text=True)
        self.assertIn("Study: Essay", page)                # the study planned for it

    def test_dashboard_shows_reminders(self):
        course_url = self.add_course()
        tomorrow = (clock.today() + timedelta(days=1)).isoformat()
        self.client.post(course_url + "/assessments", data={
            "kind": "OnlineCAT", "title": "CAT 3", "date": tomorrow,
            "weight": "10", "estimated_hours": "1"})
        page = self.client.get("/").get_data(as_text=True)
        self.assertIn("BIT223 CAT 3 is due tomorrow.", page)
        self.assertIn("0 of 1 assessments done", page)

    def test_each_kind_has_its_own_form(self):
        # All five forms are on the page; CSS shows one, so switching needs no reload.
        course_url = self.add_course()
        page = self.client.get(course_url + "?add=PhysicalCAT").get_data(as_text=True)
        forms = {}
        for chunk in page.split('<form class="panel add-form')[1:]:
            kind = chunk.split('data-kind="')[1].split('"')[0]
            forms[kind] = chunk.split("</form>")[0]
        self.assertEqual(set(forms), {"GradedAssignment", "ReadingAssignment", "OnlineCAT",
                                      "PhysicalCAT", "Exam", "ProjectPresentation",
                                      "OnlineProctoredExam", "Dissertation"})
        self.assertIn('name="panel"', forms["ProjectPresentation"])
        self.assertIn('name="platform"', forms["OnlineProctoredExam"])
        self.assertNotIn('name="venue"', forms["OnlineProctoredExam"])  # sat wherever you are
        self.assertIn('name="supervisor"', forms["Dissertation"])
        self.assertIn("Read by", forms["ReadingAssignment"])
        self.assertNotIn('name="weight"', forms["ReadingAssignment"])  # reading carries no weight
        self.assertIn("Sitting on", forms["PhysicalCAT"])
        self.assertIn('id="kind-PhysicalCAT" checked', page)  # ?add= picks the form shown first

    def test_each_exam_kind_saves_its_own_details(self):
        course_url = self.add_course()
        soon = clock.today() + timedelta(days=20)
        for data in [
            {"kind": "ProjectPresentation", "title": "Final project", "start": "10:00",
             "end": "10:30", "venue": "Lab 3", "panel": "Dr A, Dr B"},
            {"kind": "OnlineProctoredExam", "title": "Online final", "start": "14:00",
             "end": "16:00", "platform": "Moodle"},
            {"kind": "Dissertation", "title": "Thesis", "supervisor": "Dr C", "word_count": "8000"},
        ]:
            data.update(date=soon.isoformat(), weight="20", estimated_hours="5")
            response = self.client.post(course_url + "/assessments", data=data)
            self.assertEqual(response.status_code, 302, data["kind"])
        page = self.client.get(course_url).get_data(as_text=True)
        self.assertIn("10:00–10:30 in Lab 3 · panel: Dr A, Dr B", page)
        self.assertIn("14:00–16:00 online via Moodle", page)
        self.assertIn("8,000 words · supervisor: Dr C", page)
        self.assertIn("Project presentation", page)

    def test_reading_and_upcoming_exam(self):
        course_url = self.add_course()
        later = (clock.today() + timedelta(days=30)).isoformat()
        self.client.post(course_url + "/assessments", data={
            "kind": "ReadingAssignment", "title": "Chapter 4", "date": later,
            "estimated_hours": "2"})
        self.client.post(course_url + "/assessments", data={
            "kind": "Exam", "title": "Final", "date": later, "start": "09:00",
            "end": "11:00", "venue": "LT2", "weight": "50", "estimated_hours": "10"})
        page = self.client.get(course_url).get_data(as_text=True)
        self.assertIn("Not marked", page)        # the reading
        self.assertIn("After you sit it", page)  # the exam: no mark yet
        self.assertIn("09:00–11:00 in LT2", page)
        self.assertEqual(page.count("Mark done"), 1)  # only the reading can be handed in
        page = self.client.get("/upcoming").get_data(as_text=True)
        self.assertIn("Study: Final", page)  # revision is planned before the exam
        page = self.client.get("/calendar?month=" + later[:7]).get_data(as_text=True)
        self.assertIn('<span class="t">09:00</span> Final', page)  # on the calendar, with its time

    def test_tick_off_work_and_come_back(self):
        course_url = self.add_course()
        due = (clock.today() + timedelta(days=2)).isoformat()
        self.client.post(course_url + "/assessments", data={
            "kind": "GradedAssignment", "title": "Essay", "date": due,
            "weight": "20", "estimated_hours": "2"})
        page = self.client.get("/upcoming").get_data(as_text=True)
        tick = re.search(r'action="([^"]+/complete)"', page).group(1)
        # Back to the page it was ticked on, but never to another site.
        response = self.client.post(tick, data={"next": "//example.com"})
        self.assertEqual(response.headers["Location"], course_url)
        response = self.client.post(tick, data={"next": "/upcoming"})
        self.assertEqual(response.headers["Location"], "/upcoming")
        page = self.client.get("/upcoming").get_data(as_text=True)
        self.assertNotIn(tick, page)  # done: no checkbox any more

    def test_duration_filter(self):
        self.assertEqual([duration(h) for h in (4.75, 2, 0.5, 0)], ["4h 45m", "2h", "30m", "0m"])

    def test_calendar_months(self):
        this_month = clock.today().strftime("%B %Y")
        for month in ["", "?month=nonsense", "?month=1850-01"]:  # all fall back to this month
            page = self.client.get("/calendar" + month).get_data(as_text=True)
            self.assertIn(this_month, page)
        self.assertIn("March 2027", self.client.get("/calendar?month=2027-03").get_data(as_text=True))

    def test_edit_assessment_and_correct_mark(self):
        course_url = self.add_course()
        self.client.post(course_url + "/assessments", data={
            "kind": "Exam", "title": "Midterm", "date": "2026-12-01", "start": "09:00",
            "end": "11:00", "venue": "LT2", "weight": "30", "estimated_hours": "10"})
        page = self.client.get(course_url).get_data(as_text=True)
        edit_url = re.search(r'href="([^"]+/edit)"', page).group(1)
        form = self.client.get(edit_url).get_data(as_text=True)
        self.assertIn('value="LT2"', form)  # the form starts filled in
        self.client.post(edit_url, data={
            "kind": "Exam", "title": "Midterm exam", "date": "2026-12-01", "start": "09:00", "end": "11:30",
            "venue": "Main Hall", "weight": "35", "estimated_hours": "10",
            "score": "45", "out_of": "50"})
        page = self.client.get(course_url).get_data(as_text=True)
        self.assertIn("Midterm exam", page)
        self.assertIn("09:00–11:30 in Main Hall", page)
        self.assertIn("35%", page)
        self.assertIn("90.0%", page)

    def test_edit_course(self):
        course_url = self.add_course()
        self.assertIn('value="OOP I"', self.client.get(course_url).get_data(as_text=True))
        self.client.post(course_url + "/edit", data={"code": "bit224", "name": "OOP II"})
        page = self.client.get(course_url).get_data(as_text=True)
        self.assertIn("BIT224", page)  # codes are saved in capitals
        self.assertIn("OOP II", page)
        # A blank name is refused, and the code isn't changed either.
        page = self.client.post(course_url + "/edit", data={"code": "BIT999", "name": " "},
                                headers={"Referer": course_url}, follow_redirects=True)
        self.assertIn("Course name", page.get_data(as_text=True))
        page = self.client.get(course_url).get_data(as_text=True)
        self.assertIn("BIT224", page)
        self.assertNotIn("BIT999", page)

    def test_edit_can_change_the_kind(self):
        course_url = self.add_course()
        self.client.post(course_url + "/assessments", data={
            "kind": "Exam", "title": "Final", "date": "2027-01-20", "start": "09:00",
            "end": "11:00", "venue": "LT2", "weight": "40", "estimated_hours": "10"})
        page = self.client.get(course_url).get_data(as_text=True)
        edit_url = re.search(r'href="([^"]+/edit)"', page).group(1)
        form = self.client.get(edit_url).get_data(as_text=True)
        self.assertIn('id="kind-Exam" checked', form)  # opens on its own kind
        self.assertEqual(form.count('value="Final"'), 8)  # every kind's form starts filled in
        self.client.post(edit_url, data={
            "kind": "OnlineProctoredExam", "title": "Final", "date": "2027-01-20",
            "start": "09:00", "end": "11:00", "platform": "Moodle", "weight": "40",
            "estimated_hours": "10"})
        page = self.client.get(course_url).get_data(as_text=True)
        self.assertIn("Online proctored exam", page)
        self.assertIn("09:00–11:00 online via Moodle", page)
        self.assertEqual(self.client.post(edit_url, data={"kind": "Nonsense"}).status_code, 400)

    def test_unknown_course_is_404(self):
        self.assertEqual(self.client.get("/courses/nope").status_code, 404)


if __name__ == "__main__":
    unittest.main()
