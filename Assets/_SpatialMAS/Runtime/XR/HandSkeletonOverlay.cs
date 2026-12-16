using System;
using System.Collections.Generic;
using SpatialMAS.Core;
using UnityEngine;
using UnityEngine.Rendering;

namespace SpatialMAS.XR
{
    // One dynamic mesh for both hands. No colliders, XR devices, input events or physics.
    internal sealed class HandSkeletonOverlay : IDisposable
    {
        private static readonly int[] Parents = {
            1, -1, 1, 2, 3, 4, 0, 6, 7, 8, 9, 0, 11, 12, 13, 14, 0, 16, 17, 18, 19, 0, 21, 22, 23, 24
        };
        private readonly List<Vector3> _points = new List<Vector3>(800);
        private readonly List<Color32> _colors = new List<Color32>(800);
        private readonly List<int> _indices = new List<int>(2800);
        private readonly Mesh _mesh;
        private readonly Material _material;
        private readonly MeshRenderer _renderer;

        internal HandSkeletonOverlay(Transform parent)
        {
            var go = new GameObject("Research hand skeleton", typeof(MeshFilter), typeof(MeshRenderer));
            go.transform.SetParent(parent, false);
            _renderer = go.GetComponent<MeshRenderer>();
            _renderer.shadowCastingMode = ShadowCastingMode.Off;
            _renderer.receiveShadows = false;
            _renderer.enabled = false;
            _mesh = new Mesh { name = "Hand observations" };
            _mesh.MarkDynamic();
            go.GetComponent<MeshFilter>().sharedMesh = _mesh;
            // Same instanced stereo / vertex RGBA pass as the panel pointer. Above the translucent hand.
            _material = new Material(Resources.Load<Shader>("SpatialMASPanelEndpoint")) { renderQueue = 3110 };
            _renderer.sharedMaterial = _material;
        }

        internal void Hide() { if (_renderer != null) _renderer.enabled = false; }

        private static Color32 Tint(Color color, bool active)
        {
            if (!active) color.a *= .32f;
            return QualitySettings.activeColorSpace == ColorSpace.Linear ? color.linear : color;
        }

        internal void Draw(HandJointFrame frame, SpatialMASConfig config, HandJointSession mode)
        {
            _points.Clear();
            _colors.Clear();
            _indices.Clear();
            float joint = config != null ? Mathf.Clamp(config.handJointMarkerRadiusMeters, .0001f, .05f) : .004f;
            float bone = config != null ? Mathf.Clamp(config.handJointBoneRadiusMeters, .0001f, .03f) : .0017f;
            var matrix = _renderer.transform.worldToLocalMatrix;
            if (mode.Replay.Active)
            {
                Color32 left = Tint(config != null ? config.handJointReplayLeftColor : Color.cyan, true);
                Color32 right = Tint(config != null ? config.handJointReplayRightColor : new Color(.72f, .38f, 1), true);
                Hand(frame.Left, matrix, left, left, joint, bone);
                Hand(frame.Right, matrix, right, right, joint, bone);
            }
            else
            {
                Color32 rec = Tint(mode.RecordColor, mode.RecordingJoints);
                Color32 osc = Tint(mode.StreamColor, mode.Streaming);
                Color32 preview = Tint(config != null ? config.handJointPreviewColor : Color.white, false);
                Color32 joints = mode.RecordEnabled ? rec : mode.StreamEnabled ? osc : preview;
                Color32 bones = mode.StreamEnabled ? osc : joints;
                Hand(frame.Left, matrix, joints, bones, joint, bone);
                Hand(frame.Right, matrix, joints, bones, joint, bone);
            }
            _mesh.Clear();
            _mesh.SetVertices(_points);
            _mesh.SetColors(_colors);
            _mesh.SetTriangles(_indices, 0);
            _renderer.enabled = _points.Count != 0;
        }

        private void Hand(HandJointSide hand, Matrix4x4 matrix, Color32 joints, Color32 bones, float joint, float bone)
        {
            if (!hand.Updated || hand.Source == HandJointSource.Controller) return;
            for (int id = 0; id < HandJointSide.Count; id++)
            {
                if ((hand.Valid & (1u << id)) == 0) continue;
                Vector3 p = hand.Poses[id].position;
                int parent = Parents[id];
                if (parent >= 0 && (hand.Valid & (1u << parent)) != 0)
                {
                    Vector3 q = hand.Poses[parent].position;
                    Vector3 axis = (q - p).normalized;
                    Vector3 u = Vector3.Cross(axis, Mathf.Abs(axis.y) < .9f ? Vector3.up : Vector3.right).normalized * bone;
                    Vector3 v = Vector3.Cross(axis, u);
                    int start = _points.Count;
                    Ring(matrix, p, u, v, bones);
                    Ring(matrix, q, u, v, bones);
                    Connect(start, start + 4);
                }
                int ring = _points.Count;
                Ring(matrix, p, Vector3.right * joint, Vector3.up * joint, joints);
                Add(matrix, p + Vector3.forward * joint, joints);
                Add(matrix, p - Vector3.forward * joint, joints);
                for (int i = 0; i < 4; i++)
                {
                    Triangle(ring + i, ring + (i + 1) % 4, ring + 4);
                    Triangle(ring + i, ring + (i + 1) % 4, ring + 5);
                }
            }
        }

        private void Add(Matrix4x4 m, Vector3 p, Color32 color)
        {
            _points.Add(m.MultiplyPoint3x4(p));
            _colors.Add(color);
        }

        private void Ring(Matrix4x4 m, Vector3 p, Vector3 u, Vector3 v, Color32 color)
        {
            Add(m, p + u, color); Add(m, p + v, color);
            Add(m, p - u, color); Add(m, p - v, color);
        }

        private void Connect(int a, int b)
        {
            for (int i = 0; i < 4; i++)
            {
                int next = (i + 1) % 4;
                Triangle(a + i, b + i, a + next);
                Triangle(a + next, b + i, b + next);
            }
        }

        private void Triangle(int a, int b, int c)
        {
            _indices.Add(a); _indices.Add(b); _indices.Add(c);
        }

        public void Dispose()
        {
            if (_renderer != null) UnityEngine.Object.Destroy(_renderer.gameObject);
            UnityEngine.Object.Destroy(_mesh);
            UnityEngine.Object.Destroy(_material);
        }
    }
}
