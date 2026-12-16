using System;
using System.Globalization;
using System.Text;
using UnityEngine;

namespace SpatialMAS.XR
{
    /// <summary>Wide, invariant, fixed-order observations. Metadata comes first for fast timeline indexing.</summary>
    public static class HandJointCsv
    {
        public const string FileName = "xr_hand_joints.csv";
        public static readonly string Header = BuildHeader();
        private static readonly CultureInfo Invariant = CultureInfo.InvariantCulture;
        [ThreadStatic] private static StringBuilder _row;
        [ThreadStatic] private static char[] _number;

        private static string BuildHeader()
        {
            var header = new StringBuilder("TimestampISO,ElapsedMs,SampleId,Frame,SessionId,SchemaVersion,TrackingRevision,CalibrationRevision,CoordinatesValid");
            foreach (string side in new[] { "L", "R" })
                foreach (string key in new[] { "source", "updated", "valid_mask", "fidelity_mask", "radius_mask", "hand_scale_sensor", "hand_scale_current" })
                    header.Append(',').Append(side).Append('_').Append(key);
            foreach (string side in new[] { "L", "R" })
                for (int id = 0; id < HandJointSide.Count; id++)
                    foreach (string field in new[] { "x_m", "y_m", "z_m", "qx", "qy", "qz", "qw", "radius_m" })
                        // XR Hands aliases Wrist and BeginMarker. Keep files portable across Mono and IL2CPP.
                        header.Append(',').Append(side).Append('_').Append(id == 1 ? "Wrist" :
                            HandJointSide.UnityJoint(id).ToString()).Append('_').Append(field);
            return header.ToString();
        }

        public static string Format(HandJointFrame frame)
        {
            var sb = (_row ??= new StringBuilder(6144)).Clear();
            sb.Append(frame.TimestampUtc.ToString("O", Invariant)).Append(',').Append(frame.ElapsedMs.ToString("R", Invariant))
                .Append(',').Append(frame.SampleId).Append(',').Append(frame.Frame).Append(',').Append(frame.SessionId)
                .Append(',').Append(HandJointFrame.Version).Append(',').Append(frame.TrackingRevision)
                .Append(',').Append(frame.CalibrationRevision).Append(frame.CoordinatesValid ? ",1" : ",0");
            Summary(sb, frame.Left);
            Summary(sb, frame.Right);
            Values(sb, frame.Left);
            Values(sb, frame.Right);
            return sb.ToString();
        }

        private static void Number(StringBuilder sb, float? value)
        {
            sb.Append(',');
            if (!value.HasValue) return;
            var buffer = _number ??= new char[32];
            if (!value.Value.TryFormat(buffer, out int written, "R", Invariant))
                throw new FormatException("Hand joint number exceeded float32 capacity.");
            sb.Append(buffer, 0, written);
        }

        private static void Summary(StringBuilder sb, HandJointSide hand)
        {
            sb.Append(',').Append(hand.Source).Append(hand.Updated ? ",1," : ",0,").Append(hand.Valid)
                .Append(',').Append(hand.Fidelity).Append(',').Append(hand.Radii);
            Number(sb, hand.SensorScale);
            Number(sb, hand.CurrentScale);
        }

        private static void Values(StringBuilder sb, HandJointSide hand)
        {
            for (int i = 0; i < HandJointSide.Count; i++)
            {
                uint bit = 1u << i;
                if ((hand.Valid & bit) != 0)
                {
                    Pose pose = hand.Poses[i];
                    Number(sb, pose.position.x); Number(sb, pose.position.y); Number(sb, pose.position.z);
                    Number(sb, pose.rotation.x); Number(sb, pose.rotation.y); Number(sb, pose.rotation.z); Number(sb, pose.rotation.w);
                }
                else sb.Append(',', 7);
                Number(sb, (hand.Radii & bit) != 0 ? hand.Radius[i] : (float?)null);
            }
        }

        private ref struct Row
        {
            private ReadOnlySpan<char> _rest;
            public bool Bad, End;
            public Row(ReadOnlySpan<char> text) { _rest = text; Bad = End = false; }
            public ReadOnlySpan<char> Next()
            {
                if (End) { Bad = true; return default; }
                int end = _rest.IndexOf(',');
                if (end < 0) { End = true; return _rest; }
                var token = _rest.Slice(0, end);
                _rest = _rest.Slice(end + 1);
                return token;
            }
            public int Int()
            {
                if (!int.TryParse(Next(), NumberStyles.None, Invariant, out var n)) Bad = true;
                return n;
            }
            public bool Flag()
            {
                int n = Int();
                if (n > 1) Bad = true;
                return n == 1;
            }
            public float Float()
            {
                if (!float.TryParse(Next(), NumberStyles.Float, Invariant, out float n) || !float.IsFinite(n)) Bad = true;
                return n;
            }
            public float? Scale()
            {
                var value = Next();
                if (value.Length == 0) return null;
                if (!float.TryParse(value, NumberStyles.Float, Invariant, out var n) || !float.IsFinite(n) || n <= 0) Bad = true;
                return n;
            }
            public bool Side(HandJointSide target)
            {
                var source = Next();
                HandJointSource kind = HandJointSource.Unknown;
                if (source.SequenceEqual("Optical".AsSpan())) kind = HandJointSource.Optical;
                else if (source.SequenceEqual("Controller".AsSpan())) kind = HandJointSource.Controller;
                else if (!source.SequenceEqual("Unknown".AsSpan())) Bad = true;
                bool updated = Flag();
                uint valid = (uint)Int(), fidelity = (uint)Int(), radii = (uint)Int();
                float? sensor = Scale(), current = Scale();
                if (valid > HandJointSide.All || radii > HandJointSide.All || (fidelity & ~valid) != 0 ||
                    ((!updated || kind == HandJointSource.Controller) &&
                    (valid != 0 || radii != 0 || sensor.HasValue || current.HasValue))) Bad = true;
                if (target != null)
                {
                    target.Clear();
                    target.Source = kind;
                    target.Updated = updated;
                    target.Valid = valid;
                    target.Fidelity = fidelity;
                    target.Radii = radii;
                    target.SensorScale = sensor;
                    target.CurrentScale = current;
                }
                return valid != HandJointSide.All;
            }
            public void Values(HandJointSide target)
            {
                for (int i = 0; i < HandJointSide.Count && !Bad; i++)
                {
                    uint bit = 1u << i;
                    if ((target.Valid & bit) != 0)
                    {
                        var pose = new Pose(new Vector3(Float(), Float(), Float()), new Quaternion(Float(), Float(), Float(), Float()));
                        if (!HandJointSide.Usable(pose)) Bad = true;
                        target.Poses[i] = pose;
                    }
                    else for (int n = 0; n < 7; n++) if (!Next().IsEmpty) Bad = true;
                    if ((target.Radii & bit) != 0)
                    {
                        target.Radius[i] = Float();
                        if (target.Radius[i] < 0) Bad = true;
                    }
                    else if (!Next().IsEmpty) Bad = true;
                }
            }
        }

        public static bool TryReadIndex(ReadOnlySpan<char> line, out double elapsedMs, out bool leftGap,
            out bool rightGap, out int trackingRevision)
        {
            var row = new Row(line);
            return ReadMetadata(ref row, null, out elapsedMs, out leftGap, out rightGap, out trackingRevision);
        }

        public static bool TryParse(ReadOnlySpan<char> line, HandJointFrame target)
        {
            var row = new Row(line);
            if (target == null || !ReadMetadata(ref row, target, out _, out _, out _, out _)) return false;
            row.Values(target.Left);
            row.Values(target.Right);
            return row.End && !row.Bad;
        }

        private static bool ReadMetadata(ref Row row, HandJointFrame target, out double elapsedMs, out bool leftGap,
            out bool rightGap, out int trackingRevision)
        {
            var timestamp = row.Next();
            if (!double.TryParse(row.Next(), NumberStyles.Float, Invariant, out elapsedMs) ||
                !double.IsFinite(elapsedMs) || elapsedMs < 0) row.Bad = true;
            int sample = row.Int(), frame = row.Int();
            var session = row.Next();
            if (row.Int() != HandJointFrame.Version) row.Bad = true;
            trackingRevision = row.Int();
            int calibration = row.Int();
            bool coordinates = row.Flag();
            leftGap = row.Side(target?.Left) || !coordinates;
            rightGap = row.Side(target?.Right) || !coordinates;
            if (target != null)
            {
                if (!DateTime.TryParseExact(timestamp, "O", Invariant, DateTimeStyles.RoundtripKind, out target.TimestampUtc))
                    return false;
                target.SessionId = session.ToString();
                target.ElapsedMs = elapsedMs;
                target.SampleId = sample;
                target.Frame = frame;
                target.TrackingRevision = trackingRevision;
                target.CalibrationRevision = calibration;
                target.CoordinatesValid = coordinates;
            }
            return !row.Bad && !row.End;
        }
    }
}
