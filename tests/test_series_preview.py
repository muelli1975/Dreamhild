from queue import Queue
from unittest import TestCase
from unittest.mock import Mock, patch
from PIL import Image
from app import App


class SeriesPreview(TestCase):
    def setUp(self):
        self.ui=Mock(events=Queue(),follow_latest=True,closing=False,busy=False,pending_preview=None,preview_after=0.0)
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
            with patch('app.Image.open',return_value=Image.new('RGB',(16,16))):
                self.drain(15.1)
            getattr(self.ui,'accept_'+kind).assert_called_once()
            self.drain(18)
            self.ui.canvas.set_images.assert_not_called()
            self.assertIsNone(self.ui.pending_preview)
