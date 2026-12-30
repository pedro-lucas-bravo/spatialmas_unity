using System;
using SpatialMAS.XR;

namespace SpatialMAS.Networking
{
    public partial class OscProtocolRouter
    {
        private const string JointPrefix = "/xr/hands/joints/";
        private HandJointSession _joints;
        private bool _registered, _requestedJointState;

        private void RegisterDestination(string host, int port, bool explicitPair = true)
        {
            string previous = _client.RemoteIp;
            int previousPort = _client.RemotePort;
            if (!_client.SetDestination(host, port)) return;
            if (_client.RemoteIp != previous || previousPort != port)
            {
                _requestedJointState = false;
                _researcherSubscribed = false;
                _packSubscribed = false;
                _registered = false;
            }
            // An empty legacy alive ping must not register the default localhost receiver.
            if (explicitPair && System.Net.IPAddress.TryParse(_client.RemoteIp, out var address))
                _registered = address.AddressFamily == System.Net.Sockets.AddressFamily.InterNetwork;
            if (_joints != null) _joints.HasDestination = _registered;
        }

        public void BindHandJoints(HandJointSession session)
        {
            if (_joints != null)
            {
                _joints.StreamFrame -= SendJoints;
                _joints.StateChanged -= SendJointState;
                _joints.QualityChanged -= SendJointQuality;
                _joints.HasDestination = false;
            }
            _joints = session;
            if (_joints == null) return;
            _joints.HasDestination = _registered;
            _joints.StreamFrame += SendJoints;
            _joints.StateChanged += SendJointState;
            _joints.QualityChanged += SendJointQuality;
        }

        private void HandleJointControl(OscMessage message, string addr)
        {
            if (_joints == null) { ReportError(addr, "Hand joint module unavailable."); return; }
            if (addr == JointPrefix + "get")
            {
                if (message.ArgCount != 0) { ReportError(addr, "Expected no arguments."); return; }
                _requestedJointState = _registered;
                ReplyState();
                SendJointQuality();
                return;
            }
            if (message.ArgCount != 1 || !(message.Arguments[0] is int value) || (value != 0 && value != 1))
            {
                ReportError(addr, "Expected an integer 0 or 1.");
                return;
            }
            bool record = addr == JointPrefix + "record";
            _requestedJointState = _registered;
            if (record && _joints.IsRecording)
            {
                ReportError(addr, "Stop recording before changing hand joint inclusion.");
                ReplyState();
                return;
            }
            bool enable = value != 0;
            if ((record ? _joints.RecordEnabled : _joints.StreamEnabled) == enable) ReplyState();
            else if (record) _joints.RecordEnabled = enable;
            else _joints.StreamEnabled = enable;
        }

        private static int Bit(bool value) => value ? 1 : 0;

        private void SendJointState()
        {
            // The legacy client has a localhost default. Explicit destination registration is
            // required for joint data, including when a researcher opts in from the panel.
            if (!_registered || (!_joints.RecordEnabled && !_joints.StreamEnabled && !_requestedJointState)) return;
            _requestedJointState = true;
            ReplyState();
        }

        private void ReplyState()
        {
            if (!_registered) return;
            SendAndLog(new OscMessage(JointPrefix + "state", HandJointFrame.Version, Bit(_joints.RecordEnabled),
                Bit(_joints.StreamEnabled), Bit(_joints.IsRecording), Bit(_joints.RecordingJoints),
                Bit(_joints.HasDestination), Bit(_joints.Streaming), Bit(_joints.Replay.Active)));
        }

        private void SendJointQuality()
        {
            if (!_registered) return;
            HandQuality l = _joints.Left, r = _joints.Right;
            SendAndLog(new OscMessage(JointPrefix + "quality", HandJointFrame.Version,
                (int)l.Source, l.Valid, l.Rate, l.Gaps, Bit(l.Warning),
                (int)r.Source, r.Valid, r.Rate, r.Gaps, Bit(r.Warning)));
        }

        private void SendJoints(HandJointFrame frame)
        {
            // A live stream must not quietly persist finger data in osc_traffic.csv when
            // Record is off. Log only the correlation ID for these two high-volume messages.
            for (int side = 0; side < 2; side++)
            {
                var message = JointPacket(frame, side == 0);
                _client.Send(message);
                _bus.LogOscTraffic("OUT", message.Address, "SampleId=" + frame.SampleId);
            }
        }

        internal static OscMessage JointPacket(HandJointFrame frame, bool left)
        {
            var hand = left ? frame.Left : frame.Right;
            object[] args = new object[16 + 8 * HandJointSide.Count];
            args[0] = HandJointFrame.Version;
            args[1] = frame.SampleId;
            args[2] = (long)Math.Round(frame.ElapsedMs * 1000d);
            args[3] = frame.Frame;
            args[4] = (int)hand.Source;
            args[5] = Bit(hand.Updated);
            args[6] = Bit(frame.CoordinatesValid);
            args[7] = frame.TrackingRevision;
            args[8] = frame.CalibrationRevision;
            args[9] = (int)hand.Valid;
            args[10] = (int)hand.Fidelity;
            args[11] = (int)hand.Radii;
            args[12] = Bit(hand.SensorScale.HasValue) | (Bit(hand.CurrentScale.HasValue) << 1);
            args[13] = hand.SensorScale ?? 0f;
            args[14] = hand.CurrentScale ?? 0f;
            args[15] = frame.SessionId ?? "";
            for (int i = 0, p = 16; i < HandJointSide.Count; i++)
            {
                uint bit = 1u << i;
                var pose = (hand.Valid & bit) == 0 ? default : hand.Poses[i];
                args[p++] = pose.position.x * 1000f;
                args[p++] = pose.position.y * 1000f;
                args[p++] = pose.position.z * 1000f;
                args[p++] = pose.rotation.x;
                args[p++] = pose.rotation.y;
                args[p++] = pose.rotation.z;
                args[p++] = pose.rotation.w;
                args[p++] = (hand.Radii & bit) == 0 ? 0f : hand.Radius[i] * 1000f;
            }
            return new OscMessage(JointPrefix + (left ? "left" : "right"), args);
        }
    }
}
