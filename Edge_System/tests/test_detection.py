import unittest
from Edge_System.detection import Detection, OccupancyDetector

def cat(confidence=.9, bbox=(.2,.2,.6,.6)):
    return Detection('cat', confidence, bbox)

class OccupancyTests(unittest.TestCase):
    def test_three_frames_and_continuous_occupancy(self):
        d = OccupancyDetector()
        self.assertEqual(len(d.update([cat()], 0)), 0)
        self.assertEqual(len(d.update([cat()], .1)), 0)
        self.assertEqual(len(d.update([cat()], .2)), 1)
        for i in range(3, 100):
            self.assertEqual(d.update([cat()], i/10), [])

    def test_exit_and_reentry(self):
        d = OccupancyDetector()
        for t in [0,.1,.2]: d.update([cat()], t)
        d.update([], 3.19)
        self.assertTrue(d.state['cat']['occupied'])
        d.update([], 3.2)
        self.assertFalse(d.state['cat']['occupied'])
        actual = [d.update([cat()], t) for t in [3.3,3.4,3.5]]
        self.assertEqual([len(x) for x in actual], [0,0,1])

    def test_short_occlusion_no_second_event(self):
        d = OccupancyDetector()
        for t in [0,.1,.2]: d.update([cat()], t)
        d.update([], 2)
        self.assertEqual(d.update([cat()], 2.1), [])

    def test_outside_low_confidence_and_non_interest(self):
        d = OccupancyDetector(roi=(.3,.3,.7,.7))
        for i in range(5):
            self.assertEqual(d.update([cat(.49),cat(.9,(0,0,.1,.1)),Detection('person',.99,(.4,.4,.5,.5))], i), [])

    def test_nonconsecutive_does_not_trigger(self):
        d = OccupancyDetector()
        for i in range(6):
            self.assertEqual(d.update([cat()] if i%2 == 0 else [], i), [])

    def test_multi_cat_is_one_class_and_dog_independent(self):
        d = OccupancyDetector()
        events = []
        for i in range(3):
            events += d.update([cat(.7), cat(.9), Detection('dog',.8,(0,0,.5,.5))], i)
        self.assertEqual({x.class_name for x in events}, {'cat','dog'})
        self.assertEqual(len(events), 2)

    def test_invalid_config_and_time(self):
        for options in [{'roi':(0,0,2,1)}, {'classes':['person']}, {'consecutive':0},
                        {'consecutive':1.5}, {'absent_seconds':0}, {'absent_seconds':float('nan')}]:
            with self.assertRaises(ValueError): OccupancyDetector(**options)
        d = OccupancyDetector()
        d.update([], 1)
        with self.assertRaises(ValueError): d.update([], 0)

    def test_invalid_box_and_nan_ignored(self):
        d = OccupancyDetector(consecutive=1)
        for det in [cat(float('nan')),cat(.9,(-1,0,1,1)),cat(.9,(.8,0,.2,1))]:
            self.assertEqual(d.update([det],0), [])
