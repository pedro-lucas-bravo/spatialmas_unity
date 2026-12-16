using System;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Threading;
using NUnit.Framework;
using SpatialMAS.Logging;
using SpatialMAS.XR;
using UnityEngine;

namespace SpatialMAS.Tests.EditMode
{
    public class HandJointReplayTests
    {
        private const string Session = "2026-01-01_12-00-00-000";
        private string _logs;
        private DataRecordingService _recorder;
        private HandJointReplay _replay;

        [SetUp]
        public void SetUp()
        {
            _logs = Path.Combine(Path.GetTempPath(), "SpatialMAS_Replay_" + Guid.NewGuid().ToString("N"));
            _recorder = new DataRecordingService(customLogsDirectory: _logs);
            _replay = new HandJointReplay(_recorder);
        }

        [TearDown]
        public void TearDown()
        {
            _replay.Dispose();
            _recorder.Dispose();
            if (Directory.Exists(_logs)) Directory.Delete(_logs, true);
        }

        private static HandJointFrame Frame(int id, double ms)
        {
            var frame = new HandJointFrame
            {
                SessionId = "session", SampleId = id, Frame = id + 10, ElapsedMs = ms,
                TimestampUtc = new DateTime(2026, 1, 1, 12, 0, 0, DateTimeKind.Utc).AddMilliseconds(ms)
            };
            foreach (HandJointSide hand in new[] { frame.Left, frame.Right })
            {
                hand.Valid = HandJointSide.All;
                hand.Updated = true;
                hand.Source = HandJointSource.Optical;
                for (int i = 0; i < HandJointSide.Count; ++i)
                    hand.Poses[i] = new Pose(new Vector3(id, i * .25f, hand == frame.Left ? -2 : 2), Quaternion.identity);
            }
            return frame;
        }

        private string Write(string session, params HandJointFrame[] frames)
        {
            string path = Path.Combine(Directory.CreateDirectory(Path.Combine(_logs, session)).FullName, HandJointCsv.FileName);
            using (var output = new StreamWriter(path, false, new UTF8Encoding(true)))
            {
                output.Write(HandJointCsv.Header);
                foreach (HandJointFrame frame in frames)
                {
                    output.Write(frame.SampleId % 2 == 0 ? "\n" : "\r\n");
                    output.Write(HandJointCsv.Format(frame));
                }
            }
            return path; // UTF-8 BOM, mixed line endings, no trailing newline.
        }

        private void FinishLoading()
        {
            var timer = Stopwatch.StartNew();
            while (_replay.Loading && timer.ElapsedMilliseconds < 5000)
            {
                _replay.Tick(0);
                if (_replay.Loading) Thread.Sleep(1);
            }
            Assert.IsFalse(_replay.Loading, "Indexing timed out");
        }

        private void Open(params HandJointFrame[] frames)
        {
            if (frames.Length != 0) Write(Session, frames);
            _replay.Refresh();
            _replay.Load();
            FinishLoading();
            Assert.IsTrue(_replay.Active, _replay.Status);
            Assert.IsNotNull(_replay.Current);
        }

        [Test]
        public void RecorderAndReplay_ExcludeEachOtherThroughLoadPauseCancelAndClose()
        {
            _recorder.RecordHandJoints = true;
            _recorder.StartRecording();
            _recorder.LogHandJoints(Frame(7, 0));
            _replay.Refresh();
            _replay.Load();
            Assert.IsFalse(_replay.Active);
            Assert.IsTrue(_recorder.IsRecording);
            _recorder.StopRecording();
            _replay.Load();
            Assert.IsTrue(_replay.Active && _replay.Loading && _recorder.HandReplayActive);
            Assert.IsNull(_replay.Current);
            _recorder.StartRecording();
            Assert.IsFalse(_recorder.IsRecording);
            _replay.Close();
            Assert.IsFalse(_recorder.HandReplayActive);
            Open();
            Assert.AreEqual(7, _replay.Current.SampleId);
            Assert.AreEqual(_recorder.SessionId, _replay.Current.SessionId);
            Assert.IsFalse(_replay.Playing);
            _recorder.StartRecording();
            Assert.IsFalse(_recorder.IsRecording);
            _replay.Dispose();
            Assert.IsNull(_replay.Current);
            _recorder.StartRecording();
            Assert.IsTrue(_recorder.IsRecording);
        }

        [Test]
        public void OnlyRecorderSessionsAreSelectable_AndRemovalReleasesLock()
        {
            Write("other", Frame(1, 0));
            File.WriteAllText(Path.Combine(_logs, HandJointCsv.FileName), "loose file");
            _replay.Refresh();
            Assert.IsFalse(_replay.HasSelection);
            Write(Session, Frame(1, 0));
            Write(Session + "_2", Frame(2, 0));
            _replay.Refresh();
            string first = _replay.SelectedName;
            _replay.Select(-1);
            Assert.AreNotEqual(first, _replay.SelectedName);
            _replay.Select(1);
            Assert.AreEqual(first, _replay.SelectedName);
            File.Delete(Path.Combine(_logs, first, HandJointCsv.FileName));
            _replay.Load();
            Assert.IsFalse(_replay.Active || _recorder.HandReplayActive);
        }

        [Test]
        public void SeekStepAndPlayback_UseElapsedTimeAndOriginalWorldPoses()
        {
            var samples = new HandJointFrame[128];
            for (int i = 0; i < samples.Length; ++i) samples[i] = Frame(100 + i, 500 + i * 10);
            samples[33].CalibrationRevision = 8;
            Open(samples);
            Assert.AreEqual(128, _replay.Count);
            Assert.AreEqual(1270, _replay.DurationMs);
            Assert.AreEqual(0, _replay.PositionMs);
            _replay.Step(33);
            Assert.AreEqual(8, _replay.Current.CalibrationRevision);
            Assert.AreEqual(new Vector3(133, 6.25f, -2), _replay.Current.Left.Poses[25].position);
            Assert.AreEqual(new Vector3(133, 0, 2), _replay.Current.Right.Poses[0].position);
            foreach (float speed in new[] { .25f, .5f, 1f, 2f })
            {
                _replay.Seek(0);
                _replay.Speed = speed;
                _replay.TogglePlay();
                _replay.Tick(.125f);
                Assert.AreEqual(125 * speed, _replay.PositionMs);
                Assert.AreEqual(100 + (int)(12.5f * speed), _replay.Current.SampleId);
                _replay.TogglePlay();
                _replay.Tick(1);
                Assert.AreEqual(125 * speed, _replay.PositionMs);
            }
            _replay.TogglePlay();
            _replay.Seek(.5f);
            Assert.IsFalse(_replay.Playing);
            Assert.AreEqual(163, _replay.Current.SampleId);
            _replay.TogglePlay();
            _replay.Step(-1);
            Assert.IsFalse(_replay.Playing);
            Assert.AreEqual(162, _replay.Current.SampleId);
            _replay.TogglePlay();
            _replay.Tick(5);
            Assert.IsFalse(_replay.Playing);
            Assert.AreEqual(1, _replay.Progress);
            Assert.AreEqual(227, _replay.Current.SampleId);
            _replay.TogglePlay();
            Assert.AreEqual(100, _replay.Current.SampleId);
        }

        [Test]
        public void MissingHandsAndPartialRows_AreIndependentAndNeverReuseEarlierGeometry()
        {
            var leftPartial = Frame(2, 10);
            leftPartial.Left.Valid &= ~(1u << 8);
            var rightLost = Frame(3, 20);
            rightLost.Right.Clear();
            rightLost.Right.Source = HandJointSource.Controller;
            var lost = Frame(4, 30);
            lost.Left.Clear();
            lost.Right.Clear();
            var invalid = Frame(5, 40);
            invalid.CoordinatesValid = false;
            Open(Frame(1, 0), leftPartial, rightLost, lost, invalid, Frame(6, 50));
            Assert.IsTrue(_replay.HasGap(true, .21f, .39f));
            Assert.IsFalse(_replay.HasGap(false, .21f, .39f));
            Assert.IsFalse(_replay.HasGap(true, .41f, .59f));
            Assert.IsTrue(_replay.HasGap(false, .41f, .59f));
            _replay.Step(1);
            Assert.AreEqual(leftPartial.Left.Valid, _replay.Current.Left.Valid);
            Assert.AreEqual(Vector3.zero, _replay.Current.Left.Poses[8].position);
            _replay.Step(1);
            Assert.AreEqual(0, _replay.Current.Right.Valid);
            Assert.AreEqual(HandJointSide.All, _replay.Current.Left.Valid);
            for (int i = 0; i < 2; ++i)
            {
                _replay.Step(1);
                Assert.AreEqual(0, _replay.Current.Left.Valid | _replay.Current.Right.Valid);
            }
            _replay.Step(1);
            Assert.AreEqual(HandJointSide.All, _replay.Current.Right.Valid);
        }

        [Test]
        public void TimeJumpsAndTrackingOriginChanges_BlankBothLanesBetweenExactSamples()
        {
            var recentered = Frame(4, 1000);
            recentered.TrackingRevision++;
            Open(Frame(1, 0), Frame(2, 50), Frame(3, 950), recentered);
            foreach (float time in new[] { .5f, .975f })
            {
                Assert.IsTrue(_replay.HasGap(true, time, time));
                Assert.IsTrue(_replay.HasGap(false, time, time));
                _replay.Seek(time);
                Assert.IsNull(_replay.Current);
                _replay.Step(-1);
                Assert.AreEqual(time == .5f ? 2 : 3, _replay.Current.SampleId);
            }
            _replay.Step(1);
            Assert.AreEqual(4, _replay.Current.SampleId);
            _replay.Step(-1);
            Assert.AreEqual(3, _replay.Current.SampleId);
            _replay.Seek(0);
            _replay.TogglePlay();
            _replay.Tick(.5f);
            Assert.IsNull(_replay.Current);
            _replay.Tick(.5f);
            Assert.AreEqual(4, _replay.Current.SampleId);
        }

        [Test]
        public void InvalidHeaderEmptyNonmonotonicAndTruncatedData_FailClosed()
        {
            string path = Write(Session);
            _replay.Refresh();
            foreach (string text in new[]
            {
                "unknown\n0", HandJointCsv.Header, HandJointCsv.Header + "\nbad",
                HandJointCsv.Header + "\n" + HandJointCsv.Format(Frame(1, 100)) + "\n" + HandJointCsv.Format(Frame(2, 99))
            })
            {
                File.WriteAllText(path, text);
                _replay.Load();
                FinishLoading();
                Assert.IsFalse(_replay.Active || _recorder.HandReplayActive);
                Assert.IsNull(_replay.Current);
            }
            File.WriteAllText(path, HandJointCsv.Header + "\n" + HandJointCsv.Format(Frame(1, 0)) +
                "\n" + HandJointCsv.Format(Frame(2, 10)).TrimEnd(','));
            _replay.Load();
            FinishLoading();
            _replay.Step(1);
            Assert.IsFalse(_replay.Active || _recorder.HandReplayActive);
            Assert.IsNull(_replay.Current);
        }
    }
}
