using System;
using System.Collections.Generic;
using SpatialMAS.Core;
using SpatialMAS.Logging;
using UnityEngine;
using UnityEngine.XR.Hands;

namespace SpatialMAS.XR
{
    /// <summary>Live measurements only. Replay has its own data path ending at the renderer.</summary>
    public sealed class HandJointSession : MonoBehaviour
    {
        private readonly List<XRHandSubsystem> _systems = new List<XRHandSubsystem>();
        private readonly HandJointFrame _live = new HandJointFrame();
        private readonly System.Diagnostics.Stopwatch _clock = System.Diagnostics.Stopwatch.StartNew();
        private DataRecordingService _recorder;
        private EmbodimentTelemetrySampler _telemetry;
        private SpatialCalibrationReference _reference;
        private SpatialMASConfig _config;
        private XRHandSubsystem _system;
        private HandSkeletonOverlay _overlay;
        private bool? _preview;
        private int _lastDynamic = -1;
        private double _lastObservation = double.NegativeInfinity, _nextPacket, _nextReport;
        private int _lastState = -1;
        private string _lastSession;
        private bool _stream;
        internal readonly HandQuality Left = new HandQuality(), Right = new HandQuality();
        internal event Action<HandJointFrame> StreamFrame;
        internal event Action StateChanged, QualityChanged;

        public bool ResearcherVisible { get; set; } = true;
        public HandJointReplay Replay { get; private set; }
        public bool IsRecording => _recorder?.IsRecording == true;
        public bool RecordEnabled
        {
            get => _recorder?.RecordHandJoints == true;
            set
            {
                if (_recorder == null || IsRecording || value == RecordEnabled) return;
                _recorder.RecordHandJoints = value;
                if (!value && !StreamEnabled) _preview = null;
                NotifyState();
            }
        }
        public bool StreamEnabled
        {
            get => _stream;
            set
            {
                if (value == _stream) return;
                _stream = value;
                _nextPacket = 0;
                if (!value && !RecordEnabled) _preview = null;
                NotifyState();
            }
        }
        public bool ShowSkeleton
        {
            get => _preview ?? (RecordEnabled || StreamEnabled);
            set => _preview = value;
        }
        public bool HasDestination { get; internal set; }
        public bool RecordingJoints => IsRecording && RecordEnabled;
        public bool Streaming => StreamEnabled && HasDestination;
        internal Color RecordColor => _config != null ? _config.handJointRecordColor : Color.red;
        internal Color StreamColor => _config != null ? _config.handJointStreamColor : Color.cyan;
        public string LeftQuality { get; private set; } = "L Unknown 0/26";
        public string RightQuality { get; private set; } = "R Unknown 0/26";
        public bool LeftWarning => Left.Warning;
        public bool RightWarning => Right.Warning;

        public void Initialize(DataRecordingService recorder, EmbodimentTelemetrySampler telemetry = null,
            SpatialCalibrationReference reference = null, SpatialMASConfig config = null)
        {
            Replay?.Dispose();
            _recorder = recorder ?? throw new ArgumentNullException(nameof(recorder));
            _telemetry = telemetry;
            _reference = reference;
            _config = config;
            Replay = new HandJointReplay(recorder);
            FindSubsystem();
        }

        private void FindSubsystem()
        {
            Detach();
            SubsystemManager.GetSubsystems(_systems);
            foreach (var system in _systems)
            {
                if (system == null || !system.running) continue;
                _system = system;
                system.updatedHands += OnHands;
                break;
            }
        }

        private void Detach()
        {
            if (_system != null) _system.updatedHands -= OnHands;
            _system = null;
        }

        private void OnDisable()
        {
            Detach();
            _overlay?.Hide();
            _lastObservation = double.NegativeInfinity;
        }

        private void OnDestroy()
        {
            Replay?.Dispose();
            _overlay?.Dispose();
        }

        private void OnHands(XRHandSubsystem system, XRHandSubsystem.UpdateSuccessFlags flags, XRHandSubsystem.UpdateType type)
        {
            if (type != XRHandSubsystem.UpdateType.Dynamic || _lastDynamic == Time.frameCount || system != _system) return;
            _lastDynamic = Time.frameCount;
            Observe(system, flags, _clock.Elapsed.TotalSeconds);
        }

        private void Observe(XRHandSubsystem system, XRHandSubsystem.UpdateSuccessFlags flags, double now)
        {
            Transform origin = null;
            _live.CoordinatesValid = true;
            if (_telemetry != null && (RecordingJoints || Streaming))
                _live.TrackingRevision = _telemetry.ObserveTrackingFrame(out origin, out _live.CoordinatesValid);
            else if (_telemetry != null)
                origin = XRInteractionRigSetup.GetTrackingOrigin(Camera.main);

            _live.CalibrationRevision = _reference != null ? _reference.Snapshot.Revision : 0;
            Capture(system, true, flags, origin, _live.Left);
            Capture(system, false, flags, origin, _live.Right);
            Publish(_live, now);
        }

        private static void Capture(XRHandSubsystem system, bool left, XRHandSubsystem.UpdateSuccessFlags flags,
            Transform origin, HandJointSide target)
        {
            target.Clear();
            if (system == null) return;
            target.Source = HandSourceFeature.Read(left);
            var hand = left ? system.leftHand : system.rightHand;
            var bit = left ? XRHandSubsystem.UpdateSuccessFlags.LeftHandJoints : XRHandSubsystem.UpdateSuccessFlags.RightHandJoints;
            // isTracked also requires a fresh root. Joints have independent tracking-space poses.
            if ((flags & bit) == 0 || target.Source == HandJointSource.Controller) return;
            target.Updated = true;
            if (HandScaleFeature.TryRead(left, out float sensor, out float current))
            {
                target.SensorScale = sensor;
                target.CurrentScale = current;
            }
            for (int i = 0; i < HandJointSide.Count; ++i)
            {
                var id = HandJointSide.UnityJoint(i);
                if (!system.jointsInLayout[id.ToIndex()]) continue;
                CaptureJoint(hand.GetJoint(id), i, origin, target);
            }
        }

        internal static void CaptureJoint(XRHandJoint joint, int i, Transform origin, HandJointSide target)
        {
            if (joint.TryGetPose(out var pose) && HandJointSide.Usable(pose))
            {
                Pose world = XRInteractionRigSetup.TrackingPoseToWorld(pose, origin);
                if (HandJointSide.Usable(world))
                {
                    target.Poses[i] = world;
                    target.Valid |= 1u << i;
                    if ((joint.trackingState & XRHandJointTrackingState.HighFidelityPose) != 0)
                        target.Fidelity |= 1u << i;
                }
            }
            if (joint.TryGetRadius(out float r) && float.IsFinite(r) && r > 0)
            {
                target.Radius[i] = r;
                target.Radii |= 1u << i;
            }
        }

        internal void Publish(HandJointFrame frame, double now)
        {
            _lastObservation = now;
            frame.Frame = Time.frameCount;
            frame.SampleId = ++_sequence;
            frame.ElapsedMs = now * 1000;
            frame.SessionId = "";
            frame.TimestampUtc = DateTime.UtcNow;
            Left.Observe(frame.Left, now);
            Right.Observe(frame.Right, now);
            if (IsRecording && (RecordEnabled || Streaming))
            {
                try { _recorder.LogHandJoints(frame); }
                catch (System.IO.IOException ex)
                {
                    _recorder.StopRecording();
                    Debug.LogError("[SpatialMAS] Joint recording stopped. Check available storage. " + ex.Message);
                }
            }
            if (Streaming && now >= _nextPacket)
            {
                _nextPacket = Math.Max(now, _nextPacket + .04);
                if (_nextPacket <= now) _nextPacket = now + .04;
                StreamFrame?.Invoke(frame);
            }
        }
        private int _sequence;

        internal void NotifyState()
        {
            int state = (RecordEnabled ? 1 : 0) | (StreamEnabled ? 2 : 0) | (IsRecording ? 4 : 0) |
                (HasDestination ? 8 : 0) | (_recorder?.HandReplayActive == true ? 16 : 0);
            if (_lastState == state) return;
            _lastState = state;
            StateChanged?.Invoke();
        }

        private void Update()
        {
            if (_recorder == null) return;
            double now = _clock.Elapsed.TotalSeconds;
            if (_system == null || !_system.running) FindSubsystem();
            Replay.Tick(Time.unscaledDeltaTime);
            NotifyState();

            // Some runtimes stop callbacks entirely on tracking loss. Send explicit empty markers
            // instead of resampling the last good pose. These never increment the fresh rate.
            if (_lastDynamic != Time.frameCount && now - _lastObservation >= .1)
                Observe(null, XRHandSubsystem.UpdateSuccessFlags.None, now);

            if (_lastSession != _recorder.SessionId)
            {
                _lastSession = _recorder.SessionId;
                Left.ResetGaps();
                Right.ResetGaps();
            }
            if (now >= _nextReport)
            {
                _nextReport = now + .25;
                LeftQuality = Left.Describe("L", now);
                RightQuality = Right.Describe("R", now);
                if (Streaming) QualityChanged?.Invoke();
            }
        }

        private void LateUpdate()
        {
            if (_recorder == null) return;
            var frame = Replay.Active ? Replay.Current : ShowSkeleton ? _live : null;
            if (!ResearcherVisible || frame == null || !frame.CoordinatesValid ||
                (frame.Left.Valid | frame.Right.Valid) == 0)
            {
                _overlay?.Hide();
                return;
            }
            _overlay ??= new HandSkeletonOverlay(transform);
            _overlay.Draw(frame, _config, this);
        }
    }

    internal sealed class HandQuality
    {
        internal HandJointSource Source;
        internal int Valid, Gaps;
        internal bool Warning;
        internal float Rate;
        private double _lossSince = -1, _windowStart = -1, _previous = -1;
        private int _updates;
        private bool _inGap;

        internal void ResetGaps() => Gaps = _inGap ? 1 : 0;

        internal void Observe(HandJointSide hand, double now)
        {
            Source = hand.Source;
            Valid = 0;
            for (uint bits = hand.Valid; bits != 0; bits &= bits - 1) Valid++;
            if (_windowStart < 0) _windowStart = now;
            if (hand.Updated && Valid != 0) _updates++;
            if (Valid == 0)
            {
                if (_lossSince < 0) _lossSince = now;
            }
            else _lossSince = -1;
            Warning = _lossSince >= 0 && now - _lossSince >= .5;
            bool gap = Valid < HandJointSide.Count;
            if (!_inGap && (gap || (_previous >= 0 && now - _previous > .1))) Gaps++;
            _inGap = gap;
            _previous = now;
        }

        internal string Describe(string label, double now)
        {
            if (_windowStart >= 0 && now - _windowStart >= 1)
            {
                Rate = (float)(_updates / (now - _windowStart));
                _windowStart = now;
                _updates = 0;
            }
            string status = Valid == 0 ? " lost" : Valid < HandJointSide.Count ? " partial" : "";
            return $"{(Warning ? "! " : "")}{label} {Source} {Valid}/26{status} {Rate:0} Hz · {Gaps} gaps";
        }
    }
}
