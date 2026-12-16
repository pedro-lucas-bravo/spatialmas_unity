using System;
using System.Runtime.CompilerServices;
using UnityEngine;
using UnityEngine.XR.Hands;

[assembly: InternalsVisibleTo("SpatialMAS.Tests.EditMode")]
[assembly: InternalsVisibleTo("SpatialMAS.Tests.PlayMode")]

namespace SpatialMAS.XR
{
    public enum HandJointSource { Unknown, Optical, Controller }

    public sealed class HandJointSide
    {
        public const int Count = 26;
        public const uint All = (1u << Count) - 1;
        public HandJointSource Source;
        public bool Updated;
        public uint Valid, Fidelity, Radii;
        public readonly Pose[] Poses = new Pose[Count];
        public readonly float[] Radius = new float[Count];
        public float? SensorScale, CurrentScale;

        // OpenXR's public wire IDs start with palm, wrist. Unity starts with wrist, palm.
        public static XRHandJointID UnityJoint(int id)
        {
            if (id == 0) return XRHandJointID.Palm;
            if (id == 1) return XRHandJointID.Wrist;
            if ((uint)id >= Count) throw new ArgumentOutOfRangeException(nameof(id));
            return XRHandJointID.ThumbMetacarpal + (id - 2);
        }

        public void Clear()
        {
            Source = HandJointSource.Unknown;
            Updated = false;
            Valid = Fidelity = Radii = 0;
            SensorScale = CurrentScale = null;
            Array.Clear(Poses, 0, Count);
            Array.Clear(Radius, 0, Count);
        }

        internal void CopyTo(HandJointSide target)
        {
            target.Source = Source;
            target.Updated = Updated;
            target.Valid = Valid;
            target.Fidelity = Fidelity;
            target.Radii = Radii;
            target.SensorScale = SensorScale;
            target.CurrentScale = CurrentScale;
            Array.Copy(Poses, target.Poses, Count);
            Array.Copy(Radius, target.Radius, Count);
        }

        internal static bool Usable(Pose pose) =>
            float.IsFinite(pose.position.sqrMagnitude) &&
            Math.Abs(Quaternion.Dot(pose.rotation, pose.rotation) - 1f) < .02f;
    }

    // One independent Dynamic observation. Only the recorder queue owns copies past this callback.
    public sealed class HandJointFrame
    {
        public const int Version = 1;
        public int SampleId, Frame, TrackingRevision, CalibrationRevision;
        public string SessionId = "";
        public DateTime TimestampUtc;
        public double ElapsedMs;
        public bool CoordinatesValid = true;
        public readonly HandJointSide Left = new HandJointSide(), Right = new HandJointSide();

        internal void CopyTo(HandJointFrame target)
        {
            target.SampleId = SampleId;
            target.Frame = Frame;
            target.SessionId = SessionId;
            target.TimestampUtc = TimestampUtc;
            target.ElapsedMs = ElapsedMs;
            target.TrackingRevision = TrackingRevision;
            target.CalibrationRevision = CalibrationRevision;
            target.CoordinatesValid = CoordinatesValid;
            Left.CopyTo(target.Left);
            Right.CopyTo(target.Right);
        }
    }
}
