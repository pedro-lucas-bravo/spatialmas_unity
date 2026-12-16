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
    /// <summary>Checks the runtime's per-locate source validity on the existing XR Hands trackers.</summary>
#if UNITY_EDITOR
    [OpenXRFeature(UiName = "SpatialMAS Hand Source",
        BuildTargetGroups = new[] { BuildTargetGroup.Standalone, BuildTargetGroup.Android },
        Company = "SpatialMAS",
        Desc = "Report the active tracker source when both the hand and source are valid.",
        DocumentationLink = "https://registry.khronos.org/OpenXR/specs/1.1/man/html/XrHandTrackingDataSourceStateEXT.html",
        Version = "1.0.0",
        OpenxrExtensionStrings = Extension,
        Category = FeatureCategory.Feature,
        FeatureId = "com.spatialmas.openxr.feature.handsource",
        Required = false)]
#endif
    public sealed class HandSourceFeature : OpenXRHandTrackingFeature
    {
        private const string Extension = "XR_EXT_hand_tracking_data_source";
        private static HandSample _left, _right;

        /// <summary>Read from XRHandSubsystem.updatedHands during the Dynamic update.</summary>
        public static HandJointSource Read(bool left) => (left ? _left : _right).Read(Time.frameCount);

        protected override bool OnInstanceCreate(ulong xrInstance)
        {
            ClearSamples();
            return OpenXRRuntime.IsExtensionEnabled(Extension) &&
                   OpenXRRuntime.IsExtensionEnabled(HandTracking.extensionString) &&
                   OpenXRSettings.Instance?.GetFeature<HandTracking>()?.enabled == true &&
                   base.OnInstanceCreate(xrInstance);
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

        internal struct HandSample
        {
            private HandJointSource _pending, _published;
            private int _frame;

            internal void Observe(XrStructureChain chain, XrResult result, bool handActive)
            {
                _pending = HandJointSource.Unknown;
                // Unity's Hand Tracking Data Source feature owns both the tracker request
                // and this output node. XR Hands 1.9's managed getter skips state.isActive.
                if (result != XrResult.Success || !handActive || chain == null ||
                    !chain.TryGetNode<XrHandTrackingDataSourceStateEXT>(
                        XrStructureType.HandTrackingDataSourceStateEXT, out var state) ||
                    state.isActive != 1u) return;

                _pending = state.dataSource switch
                {
                    XrHandTrackingDataSourceEXT.Unobstructed => HandJointSource.Optical,
                    XrHandTrackingDataSourceEXT.Controller => HandJointSource.Controller,
                    _ => HandJointSource.Unknown
                };
            }

            internal void Publish(bool jointsUpdated, XRHandSubsystem.UpdateType phase, int frame)
            {
                _published = jointsUpdated && phase == XRHandSubsystem.UpdateType.Dynamic
                    ? _pending : HandJointSource.Unknown;
                _pending = HandJointSource.Unknown;
                _frame = frame;
            }

            internal readonly HandJointSource Read(int frame)
                => frame == _frame ? _published : HandJointSource.Unknown;
        }
    }
}
