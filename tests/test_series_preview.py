from queue import Queue
from threading import Event
from offline import OfflineTestCase
from unittest.mock import Mock, patch
from PIL import Image
from app import App, EVENT_DRAIN_SECONDS
import language


class SeriesPreview(OfflineTestCase):
    def setUp(self):
        super().setUp()
        self.ui=Mock(events=Queue(),follow_latest=True,closing=False,busy=False,cancel=Event(),
                     pending_preview=None,preview_selection=None,preview_after=0.0)
        self.ui.events.put(('next_image',None))

    def drain(self,now):
        with patch('app.monotonic',return_value=now):
            App.drain(self.ui)

    def test_only_latest_frame_waits_and_status_is_live(self):
        self.ui.events.put(('node_status',('Sampling',20)))
        self.ui.events.put(('preview',('first',(1216,832))))
        self.drain(10)
        self.ui.status.set.assert_called_once_with('Sampling')
        self.ui.progress.set.assert_called_once_with(20)
        self.ui.events.put(('preview',('newer',(1216,832))))
        self.drain(11.9)
        self.ui.canvas.set_images.assert_not_called()
        self.drain(12)
        self.drain(12.1)
        self.ui.canvas.set_images.assert_called_once_with('newer',reference_size=(1216,832))

    def test_browsing_drops_intermediates_instead_of_replaying_them(self):
        self.ui.follow_latest=False
        self.ui.events.put(('preview',('old',(1216,832))))
        self.drain(10)
        self.ui.follow_latest=True
        self.drain(13)
        self.ui.canvas.set_images.assert_not_called()

    def test_completed_base_or_variant_supersedes_held_preview(self):
        for kind in ('base','variant'):
            self.ui.events.put(('next_image',None))
            self.ui.events.put(('preview',('intermediate',(1216,832))))
            self.drain(15)
            self.ui.events.put((kind,('picture.png',{},0.3)))
            with patch.object(self.ui.result_images,'read',return_value=Image.new('RGB',(16,16))):
                self.drain(15.1)
            getattr(self.ui,'accept_'+kind).assert_called_once()
            self.drain(18)
            self.ui.canvas.set_images.assert_not_called()
            self.assertIsNone(self.ui.pending_preview)

    def test_event_budget_yields_to_window_input(self):
        self.ui.events=Queue()
        self.ui.events.put(('node_status',('first',20)))
        self.ui.events.put(('node_status',('second',30)))
        with patch('app.monotonic',side_effect=[10,10,10+EVENT_DRAIN_SECONDS+.001]):
            App.drain(self.ui)
        self.ui.status.set.assert_called_once_with('first')
        self.assertEqual(self.ui.events.qsize(),1)
        self.ui.win.after.assert_called_once_with(1,self.ui.drain)
        self.drain(11)
        self.ui.status.set.assert_called_with('second')

    def test_cancellation_drops_stale_progress_but_preserves_finished_images(self):
        self.ui.events=Queue()
        self.ui.busy=True
        self.ui.started_at=0
        self.ui.controls=[]
        self.ui.series = None
        self.ui.queue_paused = False
        self.ui.abort_queue.side_effect = lambda: App.abort_queue(self.ui)
        self.ui.assistant=None
        self.ui.pending_preview=('held',(1216,832))
        App.start_clicked(self.ui)
        self.assertIsNone(self.ui.pending_preview)
        self.assertTrue(self.ui.cancel.is_set())
        self.ui.events.put(('status','old status'))
        self.ui.events.put(('node_status',('old progress',50)))
        self.ui.events.put(('progress',90))
        self.ui.events.put(('preview',('late',(1216,832))))
        self.ui.events.put(('base',('picture.png',{},0.3)))
        self.ui.events.put(('done','Gestoppt'))
        with (patch.object(self.ui.result_images,'read',return_value=Image.new('RGB',(16,16))),
              patch('app.ui.action') as action):
            self.drain(12)
        action.assert_called_once_with(self.ui.start, 'start')
        self.ui.start.configure.assert_called_with(text='Start', state='normal')
        self.ui.accept_base.assert_called_once()
        self.ui.canvas.set_images.assert_not_called()
        self.ui.progress.set.assert_called_once_with(0)
        self.assertFalse(self.ui.busy)
        self.ui.status.set.assert_called_with('Stopped' if language._current == 'en' else 'Gestoppt')
