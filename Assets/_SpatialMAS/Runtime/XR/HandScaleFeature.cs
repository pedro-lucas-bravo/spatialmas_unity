using System;
using System.Runtime.InteropServices;
using UnityEngine;
using UnityEngine.XR.Hands;
using UnityEngine.XR.Hands.OpenXR;
using UnityEngine.XR.Hands.OpenXR.NativeInterop;
using UnityEngine.XR.OpenXR;
using UnityEngine.XR.OpenXR.NativeTypes;
#if UNITY_EDITOR
using UnityEditor;
using UnityEditor.XR.OpenXR.Features;
#endif

namespace SpatialMAS.XR
{
    /// <summary>Queries scale in XR Hands' own xrLocateHandJointsEXT calls.</summary>
#if UNITY_EDITOR
    [OpenXRFeature(UiName = "SpatialMAS Hand Scale",
        BuildTargetGroups = new[] { BuildTargetGroup.Standalone, BuildTargetGroup.Android },
        Company = "SpatialMAS",
        Desc = "Read measured and effective hand scales when the runtime supplies them.",
        DocumentationLink = "https://registry.khronos.org/OpenXR/specs/1.1/man/html/XrHandTrackingScaleFB.html",
        Version = "1.0.0",
        OpenxrExtensionStrings = Extension,
        Category = FeatureCategory.Feature,
        FeatureId = "com.spatialmas.openxr.feature.handscale",
        Required = false)]
#endif
    public sealed class HandScaleFeature : OpenXRHandTrackingFeature
    {
        private const string Extension = "XR_FB_hand_tracking_mesh";
        private static HandSample _left, _right;

        /// <summary>
        /// Read from XRHandSubsystem.updatedHands during Dynamic, after checking the hand source.
        /// Both values are dimensionless. Ignore the outputs when this returns false.
        /// </summary>
        public static bool TryRead(bool left, out float sensor, out float current)
            => (left ? _left : _right).TryRead(Time.frameCount, out sensor, out current);

        protected override bool OnInstanceCreate(ulong xrInstance)
        {
            ClearSamples();
            return OpenXRRuntime.IsExtensionEnabled(Extension) &&
                   OpenXRRuntime.IsExtensionEnabled(HandTracking.extensionString) &&
                   OpenXRSettings.Instance?.GetFeature<HandTracking>()?.enabled == true &&
                   base.OnInstanceCreate(xrInstance);
        }

        protected override void OnSessionCreate(ulong xrSession)
        {
            base.OnSessionCreate(xrSession);
            ClearSamples();
            // XR Hands owns the chain and clears its nodes on session teardown.
            GetLocateOutputChain(XrHandEXT.Left)?.TryAddNode(XrHandTrackingScaleFB.Query);
            GetLocateOutputChain(XrHandEXT.Right)?.TryAddNode(XrHandTrackingScaleFB.Query);
        }

        protected override void OnLocateHandJointsResult(XrHandEXT hand, XrStructureChain outputChain,
            XrResult locateHandJointsResult, bool isActive)
        {
            ref var sample = ref (hand == XrHandEXT.Left ? ref _left : ref _right);
            sample.Observe(outputChain, locateHandJointsResult, isActive);
        }

        protected override void OnHandSubsystemCreated(XRHandSubsystem subsystem)
            => subsystem.preprocessJoints += OnProviderUpdate;

        private static void OnProviderUpdate(XRHandSubsystem subsystem,
            XRHandSubsystem.UpdateSuccessFlags flags, XRHandSubsystem.UpdateType phase)
        {
            int frame = Time.frameCount;
            _left.Publish((flags & XRHandSubsystem.UpdateSuccessFlags.LeftHandJoints) != 0, phase, frame);
            _right.Publish((flags & XRHandSubsystem.UpdateSuccessFlags.RightHandJoints) != 0, phase, frame);
        }

        protected override void OnHandTrackerDestroyed(XrHandEXT hand, XrResult destroyResult)
        {
            if (hand == XrHandEXT.Left) _left = default;
            else _right = default;
        }

        protected override void OnHandSubsystemDestroyed(XRHandSubsystem subsystem)
        {
            if (subsystem != null) subsystem.preprocessJoints -= OnProviderUpdate;
            ClearSamples();
        }

        protected override void OnSessionEnd(ulong xrSession)
        {
            ClearSamples();
            base.OnSessionEnd(xrSession);
        }

        protected override void OnSessionDestroy(ulong xrSession)
        {
            ClearSamples();
            base.OnSessionDestroy(xrSession);
        }

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]
        private static void ClearSamples() => _left = _right = default;

        // OpenXR 1.18 supplies the type ID but no managed struct. XrBool32 is a uint.
        [StructLayout(LayoutKind.Sequential)]
        internal struct XrHandTrackingScaleFB
        {
            public XrStructureType type;
            public IntPtr next;
            public float sensorOutput;
            public float currentOutput;
            public uint overrideHandScale;
            public float overrideValueInput;

            public static XrHandTrackingScaleFB Query => new()
            {
                type = XrStructureType.HandTrackingScaleFB,
                overrideHandScale = 0
            };
        }

        internal struct HandSample
        {
            private (float sensor, float current) _pending, _published;
            private int _frame;

            internal void Observe(XrStructureChain chain, XrResult result, bool isActive)
            {
                _pending = default;
                if (chain == null || !chain.TryGetNode<XrHandTrackingScaleFB>(
                        XrStructureType.HandTrackingScaleFB, out var scale)) return;

                // The output node persists across calls. Clear our fields so an unwritten
                // result cannot repeat an older measurement. XR Hands preserves next.
                chain.TryUpdateNode(XrHandTrackingScaleFB.Query);
                if (result != XrResult.Success || !isActive || scale.overrideHandScale != 0 ||
                    !PositiveFinite(scale.sensorOutput) || !PositiveFinite(scale.currentOutput)) return;
                _pending = (scale.sensorOutput, scale.currentOutput);
            }

            // This phase is supplied by XR Hands only after the native locate callbacks.
            // Consume both Dynamic and BeforeRender results, including failed updates.
            internal void Publish(bool jointsUpdated, XRHandSubsystem.UpdateType phase, int frame)
            {
                _published = jointsUpdated && phase == XRHandSubsystem.UpdateType.Dynamic ? _pending : default;
                _pending = default;
                _frame = frame;
            }

            internal readonly bool TryRead(int frame, out float sensor, out float current)
            {
                sensor = current = default;
                if (_frame != frame || _published.sensor <= 0f) return false;
                (sensor, current) = _published;
                return true;
            }

            private static bool PositiveFinite(float value) => value > 0f && !float.IsInfinity(value);
        }
    }
}
