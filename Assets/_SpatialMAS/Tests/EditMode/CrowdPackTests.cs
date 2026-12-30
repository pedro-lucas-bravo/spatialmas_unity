using NUnit.Framework;
using SpatialMAS.Core;
using SpatialMAS.Networking;
using SpatialMAS.Scenarios;
using SpatialMAS.XR;
using UnityEngine;

namespace SpatialMAS.Tests.EditMode
{
    public class CrowdPackTests
    {
        private const string Token = "00001111222233334444555566667777";

        [Test]
        public void ColourStripSamplesEndsAndIntermediatePixels()
        {
            Assert.IsTrue(ProximityColourMap.TryLoad("FF000000ff000000ff", out var map));
            Assert.AreEqual("ff000000ff000000ff", map.Rgb8);
            Assert.AreEqual(Color.red, map.Sample(-1f));
            Assert.AreEqual(new Color(.5f, .5f, 0f), map.Sample(.25f));
            Assert.AreEqual(Color.green, map.Sample(.5f));
            Assert.AreEqual(Color.blue, map.Sample(1.5f));
            Assert.IsTrue(ProximityColourMap.TryLoad(new string('0', 384), out _));
            Assert.IsFalse(ProximityColourMap.TryLoad(new string('0', 390), out _));
        }

        [TestCase(null)]
        [TestCase("")]
        [TestCase("000000")]
        [TestCase("000000fffffff")]
        [TestCase("000000ffffff\n")]
        [TestCase("000000fffffg")]
        [TestCase("#fffff#00000")]
        public void RejectsInvalidStrips(string rgb)
        {
            Assert.IsFalse(ProximityColourMap.TryLoad(rgb, out var map));
            Assert.IsNull(map);
        }

        [Test]
        public void LaunchRequiresBoundedDataOnly()
        {
            bool Valid(string id = "org.lab.pack", string name = "Lab map", string version = "1.2.0",
                int layout = 1, int count = 16, float speed = .5f, float space = .65f,
                float strength = 1f, float x = 0f) =>
                CrowdPack.TryCreate(Token, id, version, name, layout, new Vector3(x, 0, 0), count,
                    speed, space, strength, "ffffff000000", out _);
            Assert.IsTrue(Valid());
            Assert.IsFalse(Valid("../lab"));
            Assert.IsFalse(Valid(name: "<b>map</b>"));
            Assert.IsFalse(Valid(version: "0.02.0"));
            Assert.IsFalse(Valid(count: 121));
            Assert.IsFalse(Valid(layout: 2));
            Assert.IsFalse(Valid(speed: float.NaN));
            Assert.IsFalse(Valid(space: .1f));
            Assert.IsFalse(Valid(strength: float.PositiveInfinity));
            Assert.IsFalse(Valid(x: float.NaN));
        }

        private static CrowdPack MakePack()
        {
            Assert.IsTrue(CrowdPack.TryCreate(Token, "org.lab.pack", "1.2.0", "Lab map", 1,
                new Vector3(-1000, 1500, 250), 8, .6f, .8f, 2f, "FF00FFFF00FF", out var pack));
            return pack;
        }

        [Test]
        public void PackPacketRequiresCompletePixelsTypedFieldsAndPadding()
        {
            byte[] Wire(object layout) => OscPacketCodec.EncodeMessage(new OscMessage("/scenario/pack/load",
                2, 1, Token, "org.lab.pack", "1.0.0", "Lab map", 1, layout, 0f, 0f, 0f, 8,
                .65f, .65f, 1.5f, "112233aabbcc112233"));
            var data = Wire(0);
            Assert.IsTrue(OscPacketCodec.TryDecodeSingleMessage(data, 0, data.Length, out _));
            // Removing the last eight bytes would otherwise leave two valid pixels.
            Assert.IsFalse(OscPacketCodec.TryDecodeSingleMessage(data, 0, data.Length - 8, out _));
            data[data.Length - 1] = 1;
            Assert.IsFalse(OscPacketCodec.TryDecodeSingleMessage(data, 0, data.Length, out _));
            var booleanLayout = Wire(true);
            Assert.IsFalse(OscPacketCodec.TryDecodeSingleMessage(booleanLayout, 0, booleanLayout.Length, out _));
        }

        [Test]
        public void PackDrivesRenderedColoursAndRestoresTheOrdinaryCrowdAndRepeller()
        {
            var root = new GameObject();
            try
            {
                var bus = new SimulationCommandBus();
                var scenarios = root.AddComponent<ScenarioManager>();
                var body = root.AddComponent<XRUserEmbodimentBridge>();
                body.UserRepellerRadiusMeters = 3.5f;
                body.UserRepellerForce = 12f;
                scenarios.Initialize(bus, Vector3.zero, null, body);
                int count = 0, spawns = 0, samples = 0;
                Color last = Color.white;
                bus.OnInstantiateAgents += (_, __, n, ___, ____, _____) => { count = n; spawns++; };
                bus.OnSetAgentColor += (_, c) => { last = c; samples++; };
                var pack = MakePack();
                scenarios.LoadPack(pack);
                Assert.AreEqual(1, spawns);
                Assert.AreEqual(8, count);
                Assert.AreEqual(ScenarioLayout.RoomScale, scenarios.ActiveLayout);
                Assert.AreEqual(new Vector3(-1f, 1.5f, .25f), scenarios.ActiveScenarioCenter);
                Assert.AreEqual(.8f, body.UserRepellerRadiusMeters);
                Assert.AreEqual(Color.magenta, last, "Colours must be present even if paused before the first tick.");
                Assert.AreEqual(8, samples);
                samples = 0;
                scenarios.ActiveScenario.OnScenarioTick(.01f);
                Assert.AreEqual(8, samples);
                Assert.AreEqual(Color.magenta, last);
                scenarios.SetActiveScenarioParameter("personalSpace", 1.1f);
                scenarios.ResetActiveScenario();
                Assert.AreSame(pack, scenarios.ActivePack);
                Assert.AreEqual(1.1f, body.UserRepellerRadiusMeters);
                scenarios.LoadScenarioById(1);
                Assert.IsNull(scenarios.ActivePack);
                Assert.AreEqual(32, count);
                Assert.AreEqual(3.5f, body.UserRepellerRadiusMeters);
                Assert.AreEqual(12f, body.UserRepellerForce);
                scenarios.ActiveScenario.OnScenarioTick(.01f);
                Assert.AreNotEqual(Color.magenta, last);
                scenarios.LoadPack(pack);
                scenarios.ClearAll("local");
                Assert.IsNull(scenarios.ActivePack);
                scenarios.ResetActiveScenario();
                Assert.IsNull(scenarios.ActivePack);
            }
            finally { Object.DestroyImmediate(root); }
        }
    }
}
