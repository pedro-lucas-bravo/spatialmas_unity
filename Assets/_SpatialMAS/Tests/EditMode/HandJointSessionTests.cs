using System;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Sockets;
using NUnit.Framework;
using SpatialMAS.Core;
using SpatialMAS.Logging;
using SpatialMAS.Networking;
using SpatialMAS.XR;
using UnityEngine;
using UnityEngine.XR.Hands;
using XRHandProviderUtility = UnityEngine.XR.Hands.ProviderImplementation.XRHandProviderUtility;

namespace SpatialMAS.Tests.EditMode
{
    public class HandJointSessionTests
    {
        private const string Prefix = "/xr/hands/joints/";
        private string _dir;
        private HandJointSession _session;
        private DataRecordingService _recorder;
        private OscProtocolRouter _router;
        private OscUdpClient _client;
        private OscUdpServer _server;

        [SetUp]
        public void Init()
        {
            _dir = Path.Combine(Path.GetTempPath(), "SpatialMAS_Joints_" + Guid.NewGuid().ToString("N"));
            var bus = new SimulationCommandBus();
            _recorder = new DataRecordingService(bus, _dir);
            _session = new GameObject("Joint test").AddComponent<HandJointSession>();
            _session.Initialize(_recorder);
            _client = new OscUdpClient();
            _server = new OscUdpServer();
            _router = new OscProtocolRouter(bus, new SpatialCoordinateMapper(), _server, _client);
            _router.BindHandJoints(_session);
        }

        [TearDown]
        public void CleanUp()
        {
            _router.Dispose();
            _server.Dispose();
            _client.Dispose();
            UnityEngine.Object.DestroyImmediate(_session.gameObject);
            _recorder.Dispose();
            if (Directory.Exists(_dir)) Directory.Delete(_dir, true);
        }

        private void Send(string address, params object[] args) => _router.DispatchMessage(new OscMessage(address, args));

        private static HandJointFrame Observation()
        {
            var data = new HandJointFrame { Frame = 120, SampleId = 31, ElapsedMs = 6789012.375,
                TimestampUtc = DateTime.UtcNow, TrackingRevision = 12, CalibrationRevision = 4,
                SessionId = Guid.NewGuid().ToString("N") };
            var hand = data.Left;
            hand.Source = HandJointSource.Optical;
            hand.Updated = true;
            hand.Valid = hand.Fidelity = hand.Radii = 1u << 10;
            hand.Poses[10] = new Pose(new Vector3(1.5f, -.25f, .375f), Quaternion.Euler(10, 20, 30));
            hand.Radius[10] = .008f;
            hand.SensorScale = .98f;
            hand.CurrentScale = 1.02f;
            return data;
        }

        [Test]
        public void WireIdsAreOpenXRAndIncludeAllTips()
        {
            StringAssert.Contains("L_Wrist_x_m", HandJointCsv.Header);
            StringAssert.DoesNotContain("BeginMarker", HandJointCsv.Header);
            Assert.AreEqual(XRHandJointID.Palm, HandJointSide.UnityJoint(0));
            Assert.AreEqual(XRHandJointID.Wrist, HandJointSide.UnityJoint(1));
            var ids = Enumerable.Range(0, 26).Select(HandJointSide.UnityJoint).ToArray();
            Assert.AreEqual(26, ids.Distinct().Count());
            CollectionAssert.AreEqual(new[] { XRHandJointID.ThumbTip, XRHandJointID.IndexTip,
                XRHandJointID.MiddleTip, XRHandJointID.RingTip, XRHandJointID.LittleTip },
                new[] { ids[5], ids[10], ids[15], ids[20], ids[25] });
        }

        [Test]
        public void FreshJointUsesTrackingSpaceOnceAndRadiusValidityIsIndependent()
        {
            var frame = new HandJointSide();
            var origin = _session.transform;
            origin.SetPositionAndRotation(new Vector3(2, 3, 4), Quaternion.Euler(0, 90, 0));
            var joint = XRHandProviderUtility.CreateJoint(Handedness.Left,
                XRHandJointTrackingState.Pose | XRHandJointTrackingState.HighFidelityPose,
                XRHandJointID.IndexTip, new Pose(Vector3.forward, Quaternion.identity), .1f);
            HandJointSession.CaptureJoint(joint, 10, origin, frame);
            Assert.That(Vector3.Distance(new Vector3(3, 3, 4), frame.Poses[10].position), Is.LessThan(.0001f));
            Assert.AreEqual(origin.rotation, frame.Poses[10].rotation);
            Assert.AreEqual(1024u, frame.Valid);
            Assert.AreEqual(1024u, frame.Fidelity);
            Assert.AreEqual(0u, frame.Radii);
            var partial = XRHandProviderUtility.CreateJoint(Handedness.Left, XRHandJointTrackingState.Radius,
                XRHandJointID.ThumbTip, Pose.identity, .004f);
            HandJointSession.CaptureJoint(partial, 5, origin, frame);
            Assert.AreEqual(1024u, frame.Valid);
            Assert.AreEqual(32u, frame.Radii);
        }

        [Test]
        public void RecordLocksAcrossPanelAndOscAndRestartDoesNotLeak()
        {
            Assert.IsFalse(_session.RecordEnabled || _session.StreamEnabled || _session.ShowSkeleton);
            _session.ShowSkeleton = true;
            Assert.IsFalse(_session.RecordingJoints || _session.Streaming);
            Send(Prefix + "record", 1);
            Send("/recorder/start");
            _session.RecordEnabled = false;
            Send(Prefix + "record", 0);
            Assert.IsTrue(_session.RecordingJoints);
            Assert.IsFalse(_recorder.TryBeginHandReplay());
            var sample = Observation();
            for (int i = 1; i <= 280; ++i)
            {
                sample.Left.Poses[10].position.x = i;
                _session.Publish(sample, i * .01);
            }
            sample.Left.Clear();
            _session.Publish(sample, 3);
            string path = _recorder.ActiveHandJointsCsvPath;
            string session = _recorder.SessionId;
            Send("/recorder/stop");
            Assert.AreEqual(7, _recorder.GetRecordedLogFiles().Length);
            StringAssert.Contains("handJointSchemaVersion", File.ReadAllText(_recorder.ActiveMetadataPath));
            var lines = File.ReadAllLines(path);
            Assert.AreEqual(282, lines.Length);
            Assert.AreEqual(439, lines[0].Split(',').Length);
            for (int i = 1; i <= 280; i++)
            {
                Assert.IsTrue(HandJointCsv.TryParse(lines[i], sample));
                Assert.AreEqual(i, sample.SampleId);
                Assert.AreEqual(session, sample.SessionId);
                Assert.AreEqual(i, sample.Left.Poses[10].position.x);
                Assert.AreEqual(.008f, sample.Left.Radius[10]);
                Assert.AreEqual(.98f, sample.Left.SensorScale);
                Assert.AreEqual(1.02f, sample.Left.CurrentScale);
                Assert.AreEqual(1024u, sample.Left.Fidelity);
            }
            Assert.IsTrue(HandJointCsv.TryParse(lines[281], sample));
            Assert.IsNull(sample.Left.SensorScale);
            Assert.IsTrue(lines[281].Split(',').Skip(23).All(string.IsNullOrEmpty));
            Assert.IsFalse(HandJointCsv.TryParse(lines[1] + ",", sample));
            Assert.IsFalse(HandJointCsv.TryParse(lines[1].Replace("Optical", "Controller"), sample));
            Send(Prefix + "record", 0);
            Send("/recorder/start");
            Assert.IsNull(_recorder.ActiveHandJointsCsvPath);
            Assert.AreNotEqual(session, _recorder.SessionId);
            Assert.AreEqual(6, Directory.GetFiles(Path.GetDirectoryName(_recorder.ActiveMetadataPath)).Length);
            Send("/recorder/stop");
            Assert.IsTrue(_recorder.TryBeginHandReplay());
            Send("/recorder/start");
            _recorder.StartRecording();
            Assert.IsFalse(_recorder.IsRecording);
            _recorder.EndHandReplay();
        }

        [Test]
        public void CompleteHandFitsOneDatagramAndUsesMaskedMillimetres()
        {
            var sample = Observation();
            foreach (bool left in new[] { true, false })
            {
                var bytes = OscPacketCodec.EncodeMessage(OscProtocolRouter.JointPacket(sample, left));
                Assert.LessOrEqual(bytes.Length, 1200);
                Assert.IsTrue(OscPacketCodec.TryDecodeSingleMessage(bytes, 0, bytes.Length, out var msg));
                Assert.AreEqual(Prefix + (left ? "left" : "right"), msg.Address);
                Assert.AreEqual(224, msg.ArgCount);
                Assert.AreEqual(6789012375L, msg.Arguments[2]);
                Assert.AreEqual(sample.SessionId, msg.GetString(15));
                Assert.AreEqual(left ? 1024 : 0, msg.GetInt(9));
                Assert.AreEqual(left ? 3 : 0, msg.GetInt(12));
                Assert.AreEqual(left ? .98f : 0f, msg.GetFloat(13));
                Assert.AreEqual(left ? 1.02f : 0f, msg.GetFloat(14));
                Assert.AreEqual(left ? 1500 : 0, msg.GetFloat(96));
                Assert.AreEqual(left ? -250 : 0, msg.GetFloat(97));
                Assert.AreEqual(left ? 375 : 0, msg.GetFloat(98));
                Assert.AreEqual(left ? 8 : 0, msg.GetFloat(103));
                Assert.AreEqual(left ? sample.Left.Poses[10].rotation.w : 0, msg.GetFloat(102));
            }
        }

        [Test]
        public void LegacyPingCannotRegisterDefaultAndGetKeepsBothOffStateSynchronized()
        {
            _session.StreamEnabled = true;
            Send("/test/alive");
            Assert.IsFalse(_session.Streaming);
            _session.StreamEnabled = false;
            Send("/connect", "127.0.0.1", 63511);
            Send(Prefix + "get");
            long before = _client.TotalMessagesSent;
            Send("/recorder/start");
            Send("/recorder/stop");
            Assert.AreEqual(before + 2, _client.TotalMessagesSent);
        }

        [Test]
        public void IndependentStreamWaitsForRegistrationAndSharesRecorderClock()
        {
            using var receiver = new UdpClient(new IPEndPoint(IPAddress.Loopback, 0));
            receiver.Client.ReceiveTimeout = 1500;
            Send(Prefix + "stream", 2);
            Assert.IsFalse(_session.StreamEnabled);
            long sentAfterError = _client.TotalMessagesSent;
            Send(Prefix + "stream", 1);
            Assert.IsTrue(_session.StreamEnabled && !_session.Streaming);
            _session.Publish(Observation(), .1);
            Assert.AreEqual(sentAfterError, _client.TotalMessagesSent);
            Send("/connect", "127.0.0.1", ((IPEndPoint)receiver.Client.LocalEndPoint).Port);
            Assert.IsTrue(_session.Streaming);
            Send(Prefix + "get");
            var data = Observation();
            _session.ResearcherVisible = false;
            _session.Publish(data, 1);
            Assert.IsFalse(_session.IsRecording);
            _session.RecordEnabled = true;
            Send("/recorder/start");
            _session.Publish(data, 1.001);
            _session.Publish(data, 1.05);
            Send("/recorder/stop");
            var row = new HandJointFrame();
            Assert.IsTrue(HandJointCsv.TryParse(File.ReadAllLines(_recorder.ActiveHandJointsCsvPath).Last(), row));
            int pairs = 0;
            bool quality = false, state = false;
            var endpoint = new IPEndPoint(IPAddress.Any, 0);
            for (int i = 0; i < _client.TotalMessagesSent - sentAfterError; i++)
            {
                var bytes = receiver.Receive(ref endpoint);
                Assert.IsTrue(OscPacketCodec.TryDecodeSingleMessage(bytes, 0, bytes.Length, out var message));
                if (message.Address == Prefix + "quality") quality = true;
                if (message.Address == Prefix + "state") state = true;
                if (message.Address != Prefix + "left" && message.Address != Prefix + "right") continue;
                pairs++;
                if (pairs <= 2) Assert.AreEqual("", message.GetString(15));
                else
                {
                    Assert.AreEqual(row.SessionId, message.GetString(15));
                    Assert.AreEqual(row.SampleId, message.GetInt(1));
                    Assert.AreEqual((long)Math.Round(row.ElapsedMs * 1000), message.Arguments[2]);
                }
            }
            Assert.AreEqual(4, pairs);
            Assert.IsTrue(quality && state);
            _session.StreamEnabled = false;
            Assert.IsFalse(_session.Streaming);
        }

        [Test]
        public void QualityCountsLossEpisodesAndWarnsOnlyAfterSustainedLoss()
        {
            var q = new HandQuality();
            var hand = Observation().Left;
            hand.Valid = HandJointSide.All;
            q.Observe(hand, 0);
            hand.Valid = 1;
            q.Observe(hand, .01);
            StringAssert.Contains("partial", q.Describe("L", .01));
            hand.Clear();
            q.Observe(hand, .02);
            q.Observe(hand, .49);
            Assert.IsFalse(q.Warning);
            q.Observe(hand, .53);
            Assert.IsTrue(q.Warning);
            Assert.AreEqual(1, q.Gaps);
            StringAssert.Contains("lost", q.Describe("L", .53));
            hand.Valid = HandJointSide.All;
            q.Observe(hand, .54);
            Assert.IsFalse(q.Warning);
            Assert.AreEqual(26, q.Valid);
        }
    }
}
