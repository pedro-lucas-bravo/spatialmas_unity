using System;
using System.Runtime.InteropServices;
using NUnit.Framework;
using SpatialMAS.XR;
using UnityEditor;
using UnityEngine.XR.Hands;
using UnityEngine.XR.Hands.OpenXR;
using UnityEngine.XR.Hands.OpenXR.NativeInterop;
using UnityEngine.XR.OpenXR;
using UnityEngine.XR.OpenXR.NativeTypes;
using Scale = SpatialMAS.XR.HandScaleFeature.XrHandTrackingScaleFB;

namespace SpatialMAS.Tests.EditMode
{
    public class HandScaleFeatureTests
    {
        [TestCase(BuildTargetGroup.Standalone)]
        [TestCase(BuildTargetGroup.Android)]
        public void ProjectRequestsHandScaleAndTracking(BuildTargetGroup target)
        {
            var settings = OpenXRSettings.GetSettingsForBuildTargetGroup(target);
            Assert.IsTrue(settings?.GetFeature<HandTracking>()?.enabled, target.ToString());
            Assert.IsTrue(settings?.GetFeature<HandScaleFeature>()?.enabled, target.ToString());
        }

        [Test]
        public void ScaleQueryMatchesOpenXrAbiAndNeverRequestsAnOverride()
        {
            int header = 2 * IntPtr.Size;
            Assert.AreEqual(1000110003u, (uint)Scale.Query.type);
            Assert.AreEqual(IntPtr.Size, Marshal.OffsetOf<Scale>(nameof(Scale.next)).ToInt32());
            Assert.AreEqual(header, Marshal.OffsetOf<Scale>(nameof(Scale.sensorOutput)).ToInt32());
            Assert.AreEqual(header + 4, Marshal.OffsetOf<Scale>(nameof(Scale.currentOutput)).ToInt32());
            Assert.AreEqual(header + 8, Marshal.OffsetOf<Scale>(nameof(Scale.overrideHandScale)).ToInt32());
            Assert.AreEqual(header + 12, Marshal.OffsetOf<Scale>(nameof(Scale.overrideValueInput)).ToInt32());
            Assert.AreEqual(header + 16, Marshal.SizeOf<Scale>());
            Assert.AreEqual(0u, Scale.Query.overrideHandScale);
        }

        [Test]
        public void FreshPairSurvivesOtherOutputNodesAndCannotLeakIntoAnotherUpdate()
        {
            using var chain = new XrStructureChain();
            Assert.IsTrue(chain.TryAddNode(Scale.Query));
            Assert.IsTrue(chain.TryAddNode(XrHandTrackingDataSourceStateEXT.defaultValue));
            var sample = new HandScaleFeature.HandSample();
            WritePair(chain, 0.92f, 0.95f);
            sample.Observe(chain, XrResult.Success, true);
            sample.Publish(true, XRHandSubsystem.UpdateType.Dynamic, 12);
            Assert.IsTrue(sample.TryRead(12, out float sensor, out float current));
            Assert.AreEqual(0.92f, sensor);
            Assert.AreEqual(0.95f, current);
            Assert.IsFalse(sample.TryRead(13, out _, out _));

            Assert.IsTrue(chain.TryGetNode<Scale>(XrStructureType.HandTrackingScaleFB, out var nextQuery));
            Assert.AreEqual(0u, nextQuery.overrideHandScale);
            Assert.AreNotEqual(IntPtr.Zero, nextQuery.next);
            Assert.AreEqual(2, chain.count);
            // A runtime that skips the outputs must not repeat the last pair.
            sample.Observe(chain, XrResult.Success, true);
            sample.Publish(true, XRHandSubsystem.UpdateType.Dynamic, 13);
            Assert.IsFalse(sample.TryRead(13, out _, out _));
        }

        [TestCase(0f, 1f)]
        [TestCase(1f, -1f)]
        [TestCase(float.NaN, 1f)]
        [TestCase(1f, float.PositiveInfinity)]
        public void InvalidPairIsUnavailable(float sensor, float current)
        {
            using var chain = new XrStructureChain();
            chain.TryAddNode(Scale.Query);
            WritePair(chain, sensor, current);
            var sample = new HandScaleFeature.HandSample();
            sample.Observe(chain, XrResult.Success, true);
            sample.Publish(true, XRHandSubsystem.UpdateType.Dynamic, 5);
            Assert.IsFalse(sample.TryRead(5, out _, out _));
        }

        [TestCase(XrResult.Success, true, true, XRHandSubsystem.UpdateType.BeforeRender)]
        [TestCase(XrResult.Success, true, false, XRHandSubsystem.UpdateType.Dynamic)]
        [TestCase(XrResult.Success, false, true, XRHandSubsystem.UpdateType.Dynamic)]
        [TestCase(XrResult.LossPending, true, true, XRHandSubsystem.UpdateType.Dynamic)]
        public void NonObservationRetiresScaleEvenWithinOneFrame(XrResult result, bool active,
            bool jointsUpdated, XRHandSubsystem.UpdateType phase)
        {
            using var chain = new XrStructureChain();
            var sample = new HandScaleFeature.HandSample();
            sample.Observe(chain, XrResult.Success, true);
            sample.Publish(true, XRHandSubsystem.UpdateType.Dynamic, 6);
            Assert.IsFalse(sample.TryRead(6, out _, out _));

            chain.TryAddNode(Scale.Query);
            WritePair(chain, 1.1f, 1.2f);
            sample.Observe(chain, XrResult.Success, true);
            sample.Publish(true, XRHandSubsystem.UpdateType.Dynamic, 6);
            Assert.IsTrue(sample.TryRead(6, out _, out _));

            WritePair(chain, 0.9f, 1f);
            sample.Observe(chain, result, active);
            sample.Publish(jointsUpdated, phase, 6);
            Assert.IsFalse(sample.TryRead(6, out _, out _));
            sample.Publish(true, XRHandSubsystem.UpdateType.Dynamic, 7);
            Assert.IsFalse(sample.TryRead(7, out _, out _));
        }

        private static void WritePair(XrStructureChain chain, float sensor, float current)
        {
            var result = Scale.Query;
            result.sensorOutput = sensor;
            result.currentOutput = current;
            Assert.IsTrue(chain.TryUpdateNode(result));
        }
    }
}
