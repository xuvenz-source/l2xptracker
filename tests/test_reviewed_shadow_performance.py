import unittest
from unittest.mock import patch
from performance_stats import PerformanceStats
from resource_monitor import ResourceMonitor
import experimental_tahoma as e

class ReviewedShadowPerformanceTests(unittest.TestCase):
    def test_all_shadow_operations_are_registered_and_counted(self):
        stats=PerformanceStats()
        readers=((e.compare_reviewed_yellow_digits,'reviewed_yellow_shadow.numeric_candidate',(None,None),'recognition_reviewed_yellow_digit_shadow'),
                 (e.compare_reviewed_yellow_name,'reviewed_yellow_shadow.name_candidate',(None,None),'recognition_reviewed_yellow_name_shadow'),
                 (e.compare_reviewed_blue,'reviewed_colour_shadow.blue_candidate',(None,),'recognition_reviewed_blue_shadow'),
                 (e.compare_reviewed_green_name,'reviewed_colour_shadow.green_candidate',(None,None),'recognition_reviewed_green_name_shadow'))
        with patch('performance_stats.performance',stats),patch.object(e,'active',return_value=True),patch.object(e,'count'):
            for reader,path,args,operation in readers:
                with patch(path,return_value=(None,'layout')):
                    reader(*args)
                self.assertEqual(stats.operation(operation)['calls'],1)
                self.assertIn(operation,stats.report()['operations'])
        self.assertTrue(all(stats.operation(r[3])['errors']==0 for r in readers))

    def test_registered_shadow_cpu_is_visible_to_resource_spike_recorder(self):
        stats=PerformanceStats();monitor=ResourceMonitor(True)
        monitor.poll(stats,{},wall=0,cpu=0,memory=lambda:None,gui=lambda:(None,None))
        for name in ('yellow_digit','yellow_name','blue','green_name'):
            stats.record('recognition_reviewed_'+name+'_shadow',.02,cpu=.01)
        monitor.poll(stats,{},wall=.5,cpu=.2,memory=lambda:None,gui=lambda:(None,None))
        operations=monitor.report()['peak']['top_operations']
        self.assertEqual({r['operation'] for r in operations},
            {'recognition_reviewed_'+name+'_shadow' for name in ('yellow_digit','yellow_name','blue','green_name')})
        self.assertTrue(all(r['calls']==1 and r['cpu_ms']==10. for r in operations))
