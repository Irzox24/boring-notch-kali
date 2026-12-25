"""Exercise event-driven workers without launching pactl or contacting players."""
import threading
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import activity
import audio_bridge as bridge
import media
import system_state as system


class BackendEfficiency(unittest.TestCase):
    def test_only_audio_request_wakes_idle_capture(self):
        state=bridge.State()
        sleeping=threading.Event()
        finished=threading.Event()
        wait=state.lock.wait
        def sleeping_wait(timeout):
            sleeping.set()
            return wait(timeout)
        def worker():
            state.wait_for_audio()
            finished.set()
        with patch.object(bridge,'STOP',threading.Event()), patch.object(state.lock,'wait',sleeping_wait):
            thread=threading.Thread(target=worker)
            thread.start()
            try:
                self.assertTrue(sleeping.wait(1))
                state.get(False)
                state.publish([])
                self.assertFalse(finished.wait(.025))
                state.get(True)
                self.assertTrue(finished.wait(.5))
            finally:
                bridge.STOP.set()
                with state.lock: state.lock.notify_all()
                thread.join(1)
        self.assertFalse(thread.is_alive())
        # A request that arrived just before the wait must not be lost.
        with patch.object(state.lock,'wait',side_effect=AssertionError('lost wake')):
            state.wait_for_audio()

    def test_blocked_media_commands_wake_on_close(self):
        client=media.Client()
        waiting=threading.Event()
        get=client.actions.get
        def receive(*args,**kwargs):
            waiting.set()
            return get(*args,**kwargs)
        with patch.object(client.actions,'get',side_effect=receive) as read:
            worker=threading.Thread(target=client.commands,daemon=True)
            worker.start()
            try:
                self.assertTrue(waiting.wait(1))
            finally:
                client.close()
                worker.join(1)
            self.assertFalse(worker.is_alive())
            read.assert_called_once_with()
        other=media.Client()
        for _ in range(other.actions.maxsize):other.send({},'PlayPause')
        other.close()
        self.assertTrue(other.stop.is_set())

    def test_idle_media_does_not_poll(self):
        client=system.SystemClient()
        with patch.object(client.media_wake,'wait',side_effect=lambda delay:client.close()) as wait:
            client.media_loop()
        wait.assert_called_once_with(None)

    def test_subscription_lifetime_and_event_routing(self):
        client=system.SystemClient()
        reader=activity.Activity(client)
        reader.mic_dirty.clear()
        def lines():
            self.assertFalse(client.audio_subscribed.is_set())
            yield b"Event 'change' on sink #1"
            self.assertTrue(client.audio_subscribed.is_set())
            self.assertTrue(client.wake.is_set())
            self.assertFalse(reader.mic_dirty.is_set())
            yield b"Event 'change' on source #3"
            self.assertTrue(reader.mic_dirty.is_set())
            reader.stop.set()
        process=MagicMock()
        process.__enter__.return_value.stdout=lines()
        with patch.object(activity.subprocess,'Popen',return_value=process):
            reader.audio()
        self.assertFalse(client.audio_subscribed.is_set())
        self.assertIsNone(reader.proc)

    def test_subscription_health_and_fallback(self):
        client=system.SystemClient()
        client.audio_subscribed.set()
        clock=[0.]
        calls=[]
        def audio():
            calls.append(clock[0])
            # The periodic health check fails once. Retry at the next poll.
            return (), 'fixture', len(calls)!=2
        def advance(delay):
            self.assertEqual(delay,2.)
            clock[0]+=delay
            if clock[0]==22:client.audio_subscribed.clear()
            if clock[0]==26:client.close()
        with patch.object(system,'time',SimpleNamespace(monotonic=lambda:clock[0])), \
             patch.object(client.wake,'wait',side_effect=advance), \
             patch.object(system,'read_audio',side_effect=audio), \
             patch.object(system,'read_battery') as battery,patch.object(system,'read_agenda') as agenda:
            client.loop()
        self.assertEqual(calls,[0.,16.,18.,22.,24.])
        self.assertEqual(battery.call_count,13)
        self.assertEqual(agenda.call_count,13)

    def test_volume_burst_and_click_refresh_without_rereading_calendar(self):
        client=system.SystemClient()
        client.audio_subscribed.set()
        clock=[0.]
        def advance(delay):
            if clock[0]==0:
                clock[0]=.12
                for _ in range(8):client.wake.set()
            elif clock[0]==.12:
                clock[0]=.25
                client.send('mute','fixture')
            else:client.close()
        with patch.object(system,'time',SimpleNamespace(monotonic=lambda:clock[0])), \
             patch.object(client.wake,'wait',side_effect=advance), \
             patch.object(system,'read_audio',return_value=((),'fixture',True)) as audio, \
             patch.object(system,'audio_action',return_value=True) as control, \
             patch.object(system,'read_battery') as battery,patch.object(system,'read_agenda') as agenda:
            client.loop()
        control.assert_called_once_with('mute','fixture')
        self.assertEqual(audio.call_count,3)
        self.assertEqual(battery.call_count,1)
        self.assertEqual(agenda.call_count,1)
