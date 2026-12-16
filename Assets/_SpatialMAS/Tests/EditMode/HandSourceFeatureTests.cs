using System;
using NUnit.Framework;
using SpatialMAS.XR;
using UnityEditor;
using UnityEngine.XR.Hands;
using UnityEngine.XR.Hands.OpenXR.NativeInterop;
using UnityEngine.XR.OpenXR;
using UnityEngine.XR.OpenXR.NativeTypes;

namespace SpatialMAS.Tests.EditMode
{
    public class HandSourceFeatureTests
    {
        [TestCase(BuildTargetGroup.Standalone)]
        [TestCase(BuildTargetGroup.Android)]
        public void SourceReaderAndUnitySourceProviderAreEnabled(BuildTargetGroup target)
        {
            var settings = OpenXRSettings.GetSettingsForBuildTargetGroup(target);
            Assert.IsTrue(settings?.GetFeature<HandSourceFeature>()?.enabled, target.ToString());
            // The Unity feature that installs the source request and output node is internal.
            Assert.IsTrue(Array.Exists(settings.GetFeatures(), feature => feature != null &&
                feature.GetType().Name == "HandTrackingDataSourceFeature" && feature.enabled));
        }

        [TestCase(XrHandTrackingDataSourceEXT.Unobstructed, HandJointSource.Optical)]
        [TestCase(XrHandTrackingDataSourceEXT.Controller, HandJointSource.Controller)]
        [TestCase((XrHandTrackingDataSourceEXT)99, HandJointSource.Unknown)]
        public void SourceRequiresAnActiveNodeOnThisLocate(XrHandTrackingDataSourceEXT source,
            HandJointSource expected)
        {
            using var chain = new XrStructureChain();
            var sample = new HandSourceFeature.HandSample();
            sample.Observe(chain, XrResult.Success, true);
            sample.Publish(true, XRHandSubsystem.UpdateType.Dynamic, 1);
            Assert.AreEqual(HandJointSource.Unknown, sample.Read(1));
            Assert.AreEqual(0, chain.count);

            // Only Unity's node is present. Scale support is independent.
            Assert.IsTrue(chain.TryAddNode(new XrHandTrackingDataSourceStateEXT(true, source)));
            sample.Observe(chain, XrResult.Success, true);
            sample.Publish(true, XRHandSubsystem.UpdateType.Dynamic, 2);
            Assert.AreEqual(expected, sample.Read(2));
            Assert.AreEqual(HandJointSource.Unknown, sample.Read(3));
            Assert.IsTrue(chain.TryGetNode<XrHandTrackingDataSourceStateEXT>(
                XrStructureType.HandTrackingDataSourceStateEXT, out var untouched));
            Assert.AreEqual(1u, untouched.isActive);
            Assert.AreEqual(source, untouched.dataSource);

            // The enum may retain a previously valid value when the source goes inactive.
            Assert.IsTrue(chain.TryUpdateNode(new XrHandTrackingDataSourceStateEXT(false, source)));
            sample.Observe(chain, XrResult.Success, true);
            sample.Publish(true, XRHandSubsystem.UpdateType.Dynamic, 3);
            Assert.AreEqual(HandJointSource.Unknown, sample.Read(3));
        }

        [TestCase(XrResult.LossPending, true, true, XRHandSubsystem.UpdateType.Dynamic)]
        [TestCase(XrResult.Success, false, true, XRHandSubsystem.UpdateType.Dynamic)]
        [TestCase(XrResult.Success, true, false, XRHandSubsystem.UpdateType.Dynamic)]
        [TestCase(XrResult.Success, true, true, XRHandSubsystem.UpdateType.BeforeRender)]
        public void FailedOrSkippedUpdatesCannotPublishOrCarryOverSource(XrResult result,
            bool handActive, bool updated, XRHandSubsystem.UpdateType phase)
        {
            using var chain = new XrStructureChain();
            Assert.IsTrue(chain.TryAddNode(new XrHandTrackingDataSourceStateEXT(
                true, XrHandTrackingDataSourceEXT.Controller)));
            var sample = new HandSourceFeature.HandSample();
            sample.Observe(chain, XrResult.Success, true);
            sample.Publish(true, XRHandSubsystem.UpdateType.Dynamic, 4);
            Assert.AreEqual(HandJointSource.Controller, sample.Read(4));
            sample.Observe(chain, result, handActive);
            sample.Publish(updated, phase, 4);
            Assert.AreEqual(HandJointSource.Unknown, sample.Read(4));
            sample.Publish(true, XRHandSubsystem.UpdateType.Dynamic, 5);
            Assert.AreEqual(HandJointSource.Unknown, sample.Read(5));
        }
    }
}
