using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Reflection;
using NUnit.Framework;
using SpatialMAS.Agents;
using SpatialMAS.Core;
using SpatialMAS.Logging;
using SpatialMAS.Networking;
using SpatialMAS.Scenarios;
using SpatialMAS.UI;
using SpatialMAS.XR;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.TestTools;
using UnityEngine.UI;
using UnityEngine.XR.Interaction.Toolkit.UI;

namespace SpatialMAS.Tests.PlayMode
{
    public class WorldPanelInteractionTests
    {
        private readonly List<GameObject> _objects = new List<GameObject>();
        private EventSystem _previousEventSystem;
        private EventSystem _eventSystem;
        private Camera _camera;
        private TestWorldPanelHud _hud;
        private SimulationCommandBus _bus;
        private DataRecordingService _jointRecorder;

        [SetUp]
        public void SetUp()
        {
            _previousEventSystem = EventSystem.current;
            _eventSystem = NewObject("Panel Test EventSystem").AddComponent<EventSystem>();
            EventSystem.current = _eventSystem;
            _camera = NewObject("Panel Test Head").AddComponent<Camera>();
            _camera.tag = "MainCamera";
            _camera.pixelRect = new Rect(0, 0, 800, 600);
            _camera.stereoTargetEye = StereoTargetEyeMask.Both;
            _bus = new SimulationCommandBus();
            _hud = NewObject("Panel Test HUD").AddComponent<TestWorldPanelHud>();
            InitializeHud();
            // Tests exercise the tracked UI path directly without requiring a physical headset.
            _hud.enabled = false;
        }

        [TearDown]
        public void TearDown()
        {
            foreach (var go in _objects) if (go != null) Object.DestroyImmediate(go);
            _objects.Clear();
            if (_jointRecorder != null)
            {
                _jointRecorder.Dispose();
                Directory.Delete(_jointRecorder.LogsDirectory, true);
                _jointRecorder = null;
            }
            if (_previousEventSystem != null && _previousEventSystem.isActiveAndEnabled)
                EventSystem.current = _previousEventSystem;
        }

        [Test]
        public void OscActivity_TracksDirectionsIndependently()
        {
            using var server = new OscUdpServer();
            using var receiver = new System.Net.Sockets.UdpClient(0);
            int port = ((System.Net.IPEndPoint)receiver.Client.LocalEndPoint).Port;
            using var client = new OscUdpClient("127.0.0.1", port);
            _hud.Initialize(_bus, new SpatialCoordinateMapper(), null, null, null, null,
                server, client, null, null);
            var status = typeof(SpatialResearcherHUD).GetMethod("OscActivityText",
                BindingFlags.Instance | BindingFlags.NonPublic);
            string Lights() => (string)status.Invoke(_hud, new object[] { false });
            Assert.AreEqual("OSC IN ○    OSC OUT ○", Lights());
            server.InjectTestMessage(new OscMessage("/input"));
            Invoke(_hud, "UpdateOscActivity");
            Assert.AreEqual("OSC IN ●    OSC OUT ○", Lights());
            typeof(SpatialResearcherHUD).GetField("_oscInUntil",
                BindingFlags.Instance | BindingFlags.NonPublic).SetValue(_hud, -1f);
            client.Send(new OscMessage("/output"));
            Invoke(_hud, "UpdateOscActivity");
            Assert.AreEqual("OSC IN ○    OSC OUT ●", Lights());
        }

        [Test]
        public void ExistingWorldPanel_RepairsCameraRaycasterAndExplicitStereoMaterials()
        {
            Transform panel = Panel;
            Object.DestroyImmediate(panel.GetComponent<TrackedDeviceGraphicRaycaster>());
            Canvas canvas = panel.GetComponent<Canvas>();
            canvas.worldCamera = null;
            canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            foreach (var graphic in panel.GetComponentsInChildren<Graphic>(true))
                if (graphic is Text || graphic is Image) graphic.material = null;
            InitializeHud();

            Assert.AreEqual(RenderMode.WorldSpace, canvas.renderMode);
            Assert.AreSame(_camera, canvas.worldCamera);
            Assert.AreSame(_camera, panel.GetComponent<TrackedDeviceGraphicRaycaster>().eventCamera);
            Assert.AreSame(_camera, _eventSystem.GetComponent<XRUIInputModule>().uiCamera);
            Material material = Resources.Load<Material>("Mat_SpatialMAS_WorldUI");
            Assert.NotNull(material);
            Assert.IsTrue(material.enableInstancing);
            Assert.AreEqual("SpatialMAS/World UI Stereo", material.shader.name);
            Assert.IsTrue(material.shader.isSupported);
            Assert.IsTrue(material.HasProperty("_StencilComp"));
            foreach (var graphic in panel.GetComponentsInChildren<Graphic>(true))
                if (graphic is Text || graphic is Image) Assert.AreSame(material, graphic.material);
        }

        [Test]
        public void BrowserTabs_JoinInsetAndRetainSelectionWhenPaletteChanges()
        {
            var inset = Panel.Find("Content Inset").GetComponent<Image>();
            var run = Panel.Find("Run").GetComponent<Button>();
            var setup = Panel.Find("Setup").GetComponent<Button>();
            Assert.AreEqual(inset.color, run.image.color);
            Assert.AreNotEqual(inset.color, setup.image.color);
            Assert.IsFalse(inset.raycastTarget);
            Assert.AreEqual(Selectable.Transition.None, run.transition);
            Assert.That(run.image.rectTransform.anchoredPosition.y - run.image.rectTransform.rect.height,
                Is.EqualTo(inset.rectTransform.anchoredPosition.y).Within(.001f));

            setup.onClick.Invoke();
            Assert.IsTrue(setup.transform.Find("Active tab marker").gameObject.activeSelf);
            Assert.IsFalse(run.transform.Find("Active tab marker").gameObject.activeSelf);
            Assert.AreEqual(inset.color, setup.image.color);
            var config = ScriptableObject.CreateInstance<SpatialMASConfig>();
            try
            {
                config.researcherPanelPalette.inset = new Color(.1f, .4f, .3f, .8f);
                config.researcherPanelPalette.inactiveTab = new Color(.2f, .2f, .25f, .9f);
                config.researcherPanelPalette.tabMarker = Color.yellow;
                config.researcherPanelPalette.buttonPressedTint = Color.red;
                Assert.IsTrue(_hud.ApplyPanelSettings(config));
                Assert.IsFalse(_hud.ApplyPanelSettings(config));
                Assert.AreEqual(config.researcherPanelPalette.inset, inset.color);
                Assert.AreEqual(inset.color, setup.image.color);
                Assert.AreEqual(config.researcherPanelPalette.inactiveTab, run.image.color);
                Assert.IsTrue(Panel.Find("Setup Content").gameObject.activeSelf);
                Assert.AreEqual(Color.yellow, setup.transform.Find("Active tab marker").GetComponent<Image>().color);
                Assert.AreEqual(Color.red, Panel.Find("Close").GetComponent<Button>().colors.pressedColor);
            }
            finally { Object.DestroyImmediate(config); }
        }

        [Test]
        public void BuiltInCrowdButtonAsksBeforeReplacingAnActiveColourMap()
        {
            var manager = NewObject("Scenarios").AddComponent<ScenarioManager>();
            manager.Initialize(_bus, Vector3.zero, null, null);
            typeof(SpatialResearcherHUD).GetField("_scenarioManager", BindingFlags.Instance | BindingFlags.NonPublic)
                .SetValue(_hud, manager);
            Assert.IsTrue(CrowdPack.TryCreate("0123456789abcdef0123456789abcdef", "lab.crowd", "1.0.0",
                "Lab map", 0, Vector3.zero, 8, .6f, .7f, 1f, "102030ffffff", out var pack));
            manager.LoadPack(pack);
            var button = Panel.Find("Run Content/1 · Crowd Avoidance").GetComponent<Button>();
            button.onClick.Invoke();
            var dialog = Panel.Find("Clear Confirmation");
            Assert.IsTrue(dialog.gameObject.activeSelf);
            Assert.AreSame(pack, manager.ActivePack);
            dialog.Find("Confirmation backdrop/Confirm").GetComponent<Button>().onClick.Invoke();
            Invoke(_hud, "ProcessDeferredUiActions");
            Assert.AreEqual(1, manager.ActiveScenarioId);
            Assert.IsNull(manager.ActivePack);
            button.onClick.Invoke();
            Assert.IsFalse(dialog.gameObject.activeSelf);
        }

        [Test]
        public void PanelTabs_ShowOnePageAndKeepClearAllBehindConfirmation()
        {
            var run = Panel.Find("Run Content").gameObject;
            var setup = Panel.Find("Setup Content").gameObject;
            var session = Panel.Find("Session Content").gameObject;
            Assert.IsTrue(run.activeSelf);
            Assert.IsFalse(setup.activeSelf);
            Assert.IsFalse(session.activeSelf);

            Panel.Find("Setup").GetComponent<Button>().onClick.Invoke();
            Assert.IsFalse(run.activeSelf);
            Assert.IsTrue(setup.activeSelf);
            var clear = setup.transform.Find("Clear All").GetComponent<Button>();
            var confirmation = Panel.Find("Clear Confirmation");
            var pendingClear = typeof(SpatialResearcherHUD).GetField("_confirmedTarget",
                BindingFlags.Instance | BindingFlags.NonPublic);
            clear.onClick.Invoke();
            Assert.IsTrue(confirmation.gameObject.activeSelf);
            Assert.AreEqual(-1, pendingClear.GetValue(_hud));
            confirmation.Find("Confirmation backdrop/Cancel").GetComponent<Button>().onClick.Invoke();
            Assert.IsFalse(confirmation.gameObject.activeSelf);
            clear.onClick.Invoke();
            confirmation.Find("Confirmation backdrop/Confirm").GetComponent<Button>().onClick.Invoke();
            Assert.AreEqual(-2, pendingClear.GetValue(_hud));

            Panel.Find("Session").GetComponent<Button>().onClick.Invoke();
            Assert.IsFalse(setup.activeSelf);
            Assert.IsTrue(session.activeSelf);
            Assert.IsFalse(session.transform.Find("Diagnostics").gameObject.activeSelf);
            session.transform.Find("Show Diagnostics").GetComponent<Button>().onClick.Invoke();
            Assert.IsTrue(session.transform.Find("Diagnostics").gameObject.activeSelf);
        }

        [Test]
        public void HandJointControls_SyncLiveOptionsAndLockOnlyRecordingDuringSession()
        {
            var joints = BindJointControls();
            var page = Panel.Find("Session Content/Hand joints");
            var record = page.Find("Live/Record").GetComponent<Toggle>();
            var stream = page.Find("Live/Stream OSC").GetComponent<Toggle>();
            var preview = page.Find("Live/Show skeleton").GetComponent<Toggle>();
            Assert.AreEqual(3, page.Find("Live").GetComponentsInChildren<Toggle>(true).Length);
            var replay = page.Find("Replay saved session").GetComponent<Button>();
            Assert.IsFalse(record.isOn || stream.isOn || preview.isOn);
            preview.isOn = true;
            ProcessControls();
            Assert.IsTrue(joints.ShowSkeleton);
            Assert.IsFalse(joints.RecordEnabled || joints.StreamEnabled);

            record.isOn = true;
            ProcessControls();
            Assert.IsTrue(joints.RecordEnabled);
            Assert.IsFalse(_jointRecorder.IsRecording, "Arming joint inclusion must not start a session.");
            _bus.SetRecordingState(true);
            ProcessControls();
            Assert.IsTrue(joints.RecordingJoints);
            Assert.IsFalse(record.interactable || replay.interactable);
            Assert.IsTrue(stream.interactable && preview.interactable);

            // Also reject a stale pointer event queued across a recording boundary.
            record.onValueChanged.Invoke(false);
            preview.isOn = false;
            stream.isOn = true;
            ProcessControls();
            Assert.IsTrue(joints.RecordEnabled && joints.StreamEnabled);
            Assert.IsFalse(joints.ShowSkeleton);
            Assert.IsTrue(System.Array.Exists(page.GetComponentsInChildren<TMPro.TextMeshProUGUI>(),
                label => label.text.Contains("REC active") && label.text.Contains("waiting for destination")));
            _bus.SetRecordingState(false);
            joints.RecordEnabled = false;
            joints.StreamEnabled = false;
            ProcessControls();
            Assert.IsTrue(record.interactable && replay.interactable);
            Assert.IsFalse(record.isOn || stream.isOn);
        }

        [Test]
        public void HandOutputIcon_IndicatesOnlyActiveOutputsAcrossTabs()
        {
            var joints = BindJointControls();
            var hand = Panel.Find("Hand output").GetComponent<RawImage>();
            var dot = Panel.Find("Hand recording").GetComponent<RawImage>();
            var waves = Panel.Find("Hand streaming").GetComponent<RawImage>();
            void Check(bool record, bool stream)
            {
                ProcessControls();
                Assert.AreEqual(record || stream, hand.enabled);
                Assert.AreEqual(record, dot.enabled);
                Assert.AreEqual(stream, waves.enabled);
                if (hand.enabled) Assert.AreEqual(stream ? joints.StreamColor : joints.RecordColor, hand.color);
                if (record) Assert.AreEqual(joints.RecordColor, dot.color);
                if (stream) Assert.AreEqual(joints.StreamColor, waves.color);
            }
            Assert.IsFalse(hand.raycastTarget || dot.raycastTarget || waves.raycastTarget);
            _bus.SetRecordingState(true);
            Check(false, false);
            _bus.SetRecordingState(false);
            joints.RecordEnabled = joints.StreamEnabled = true;
            Check(false, false);
            _bus.SetRecordingState(true);
            Check(true, false);
            Panel.Find("Run").GetComponent<Button>().onClick.Invoke();
            joints.HasDestination = true;
            Check(true, true);
            _hud.GetComponent<XRResearcherPanelLifecycle>().ResearcherMode = false;
            Check(false, false);
            _hud.GetComponent<XRResearcherPanelLifecycle>().RecoverResearcherAccess();
            _bus.SetRecordingState(false);
            Check(false, true);
            joints.StreamEnabled = false;
            Check(false, false);
        }

        [Test]
        public void HandJointStatus_CloseHidesIconWithoutAddingCameraUIOrInterruptingOutputs()
        {
            var joints = BindJointControls();
            var lifecycle = _hud.GetComponent<XRResearcherPanelLifecycle>();
            _hud.enabled = true;
            lifecycle.SetHeadsetActive(true);
            var icon = Panel.Find("Hand output").GetComponent<RawImage>();
            var cameraCanvases = Camera.main.GetComponentsInChildren<Canvas>(true);
            joints.StreamEnabled = true;
            joints.HasDestination = true;
            joints.RecordEnabled = true;
            _bus.SetRecordingState(true);
            ProcessControls();
            Assert.IsTrue(icon.isActiveAndEnabled);
            Panel.Find("Close").GetComponent<Button>().onClick.Invoke();
            ProcessControls();
            Assert.IsFalse(icon.isActiveAndEnabled);
            CollectionAssert.AreEquivalent(cameraCanvases, Camera.main.GetComponentsInChildren<Canvas>(true));
            Assert.IsTrue(joints.Streaming && joints.RecordingJoints);
            Assert.IsTrue(joints.ResearcherVisible);
            lifecycle.Show();
            ProcessControls();
            Assert.IsTrue(icon.isActiveAndEnabled);
            lifecycle.ResearcherMode = false;
            Assert.IsFalse(icon.isActiveAndEnabled || joints.ResearcherVisible);
            Assert.IsTrue(joints.Streaming && joints.RecordingJoints);
            lifecycle.RecoverResearcherAccess();
            ProcessControls();
            Assert.IsTrue(joints.ResearcherVisible);
            Assert.IsTrue(icon.isActiveAndEnabled);
            _bus.SetRecordingState(false);
            joints.StreamEnabled = joints.RecordEnabled = false;
            ProcessControls();
            Assert.IsFalse(icon.isActiveAndEnabled);
        }

        [UnityTest]
        public IEnumerator HandJointReplay_PanelLoadsSeeksStepsAndBlocksRecordingUntilExit()
        {
            var joints = BindJointControls();
            var replay = joints.Replay;
            var session = Directory.CreateDirectory(Path.Combine(_jointRecorder.LogsDirectory, "2026-01-01_12-00-00-000"));
            var frame = new HandJointFrame { SessionId = "test", TimestampUtc = System.DateTime.UtcNow };
            string first = HandJointCsv.Format(frame);
            frame.SampleId++;
            frame.ElapsedMs = 200;
            File.WriteAllLines(Path.Combine(session.FullName, HandJointCsv.FileName),
                new[] { HandJointCsv.Header, first, HandJointCsv.Format(frame) });

            var page = Panel.Find("Session Content/Hand joints");
            var record = Panel.Find("Session Content/Start recording").GetComponent<Button>();
            void Click(string path)
            {
                page.Find(path).GetComponent<Button>().onClick.Invoke();
                ProcessControls();
            }
            Click("Replay saved session");
            Assert.AreEqual(session.Name, replay.SelectedName);
            Assert.IsTrue(page.Find("Replay").gameObject.activeSelf);
            Click("Replay/Load");
            Assert.IsTrue(replay.Active);
            Assert.IsFalse(record.interactable);
            record.onClick.Invoke();
            ProcessControls();
            Assert.IsFalse(_jointRecorder.IsRecording);

            float deadline = Time.realtimeSinceStartup + 5f;
            while (replay.Loading && Time.realtimeSinceStartup < deadline)
            {
                yield return null;
                replay.Tick(0);
            }
            ProcessControls();
            Assert.AreEqual(2, replay.Count, replay.Status);
            var slider = page.Find("Replay/Playback/Scrub").GetComponent<Slider>();
            Assert.IsNotNull(slider.GetComponent<RawImage>().texture);
            Click("Replay/Playback/0.5×");
            Assert.AreEqual(.5f, replay.Speed);
            Click("Replay/Playback/Play");
            Assert.IsTrue(replay.Playing);
            slider.value = .5f;
            ProcessControls();
            Assert.IsFalse(replay.Playing);
            Assert.IsNull(replay.Current, "Seeking into a discontinuity cannot carry forward the previous pose.");
            Click("Replay/Playback/Step forward");
            Assert.AreEqual(1, replay.Index);
            Click("Replay/Playback/Step back");
            Assert.AreEqual(0, replay.Index);
            Click("Replay saved session");
            Assert.IsFalse(replay.Active);
            Assert.IsTrue(record.interactable);
        }

        [Test]
        public void HandJointOverlay_UsesWorldPointsAndDropsIncidentBonesWithoutColliders()
        {
            var session = BindJointControls();
            var frame = new HandJointFrame();
            frame.Left.Updated = true;
            frame.Left.Valid = (1u << 9) | (1u << 10);
            frame.Left.Poses[9] = new Pose(new Vector3(0, 1, 2), Quaternion.identity);
            frame.Left.Poses[10] = new Pose(new Vector3(.04f, 1, 2), Quaternion.identity);
            using var overlay = new HandSkeletonOverlay(session.transform);
            overlay.Draw(frame, null, session);
            var visual = session.transform.Find("Research hand skeleton");
            Assert.IsNull(visual.GetComponentInChildren<Collider>());
            var mesh = visual.GetComponent<MeshFilter>().sharedMesh;
            Assert.AreEqual(20, mesh.vertexCount);
            Assert.Less(Vector3.Distance(visual.TransformPoint(mesh.bounds.center), new Vector3(.02f, 1, 2)), .0001f);
            frame.Left.Valid = 1u << 10;
            overlay.Draw(frame, null, session);
            Assert.AreEqual(6, mesh.vertexCount, "A missing distal point must hide its adjacent bone.");
            frame.Left.Source = HandJointSource.Controller;
            overlay.Draw(frame, null, session);
            Assert.IsFalse(visual.GetComponent<MeshRenderer>().enabled);
        }

        private HandJointSession BindJointControls()
        {
            string temp = Path.Combine(Path.GetTempPath(), "SpatialMAS_Panel_" + System.Guid.NewGuid().ToString("N"));
            _jointRecorder = new DataRecordingService(_bus, temp);
            _hud.Initialize(_bus, new SpatialCoordinateMapper(), null, null, null, null, null, null, _jointRecorder, null);
            var joints = _hud.gameObject.AddComponent<HandJointSession>();
            joints.Initialize(_jointRecorder);
            joints.enabled = false; // Test UI actions without external input or automatic replay ticks.
            _hud.BindHandJoints(joints);
            Panel.Find("Session").GetComponent<Button>().onClick.Invoke();
            return joints;
        }

        private void ProcessControls()
        {
            Invoke(_hud, "ProcessDeferredUiActions");
            Invoke(_hud, "UpdateWorldCanvasText");
        }

        [Test]
        public void WorldPanel_WaitsForActualHeadTrackingThenRemainsAnchoredUntilManualPlacement()
        {
            Vector3 initialPosition = Panel.position;
            _camera.transform.SetPositionAndRotation(new Vector3(4f, 1.6f, -3f), Quaternion.Euler(0f, 90f, 0f));
            for (int frame = 0; frame < 8; frame++) Invoke(_hud, "UpdateWorldPanelTracking", true);
            Assert.AreEqual(initialPosition, Panel.position, "Authored or stale camera poses must not consume the pending XR placement.");
            _hud.TrackedPose = new Pose(new Vector3(2f, 1.7f, -4f), Quaternion.Euler(0f, 90f, 0f));
            _hud.TrackingAvailable = true;
            Invoke(_hud, "UpdateWorldPanelTracking", true);
            Vector3 expected = new Vector3(3.25f, 1.6f, -4f);
            Assert.That(Vector3.Distance(expected, Panel.position), Is.LessThan(0.0001f));
            _camera.transform.position += Vector3.right;
            _hud.TrackedPose = new Pose(new Vector3(-2f, 1.2f, 3f), Quaternion.identity);
            Invoke(_hud, "UpdateWorldPanelTracking", true);
            Assert.That(Vector3.Distance(expected, Panel.position), Is.LessThan(0.0001f));
            Panel.Find("Recenter").GetComponent<Button>().onClick.Invoke();
            Assert.That(Vector3.Distance(new Vector3(-2f, 1.1f, 4.25f), Panel.position), Is.LessThan(0.0001f));
        }

        [UnityTest]
        public IEnumerator TrackedRayPressAndRelease_RaycastThePanelAndLoadScenario()
        {
            int requestedScenario = -1;
            _bus.OnLoadScenario += (scenario, _) => requestedScenario = scenario;
            Panel.SetPositionAndRotation(new Vector3(0f, 0f, 2f), Quaternion.identity);
            yield return null;
            Canvas.ForceUpdateCanvases();

            var button = Panel.Find("Run Content/2 · Swarmalators").GetComponent<Button>();
            var rect = button.GetComponent<RectTransform>();
            Vector3 target = rect.TransformPoint(rect.rect.center);
            var pointer = new TestTrackedPointer(_camera.transform.position, target);
            XRUIInputModule module = _eventSystem.GetComponent<XRUIInputModule>();
            module.enableMouseInput = false;
            module.RegisterInteractor(pointer);
            try
            {
                Invoke(module, "DoProcess");
                Assert.IsTrue(module.GetTrackedDeviceModel(pointer, out TrackedDeviceModel model));
                Assert.AreSame(button.gameObject, model.currentRaycast.gameObject, "The tracked ray must hit the clickable graphic.");
                pointer.Pressed = true;
                Invoke(module, "DoProcess");
                pointer.Pressed = false;
                Invoke(module, "DoProcess");
                Invoke(_hud, "ProcessDeferredUiActions");
            Assert.AreEqual(-1, requestedScenario);
            Panel.Find("Clear Confirmation/Confirmation backdrop/Confirm").GetComponent<Button>().onClick.Invoke();
            Invoke(_hud, "ProcessDeferredUiActions");
                Assert.AreEqual(2, requestedScenario, "A real XR pointer press/release must invoke the scenario action.");
            }
            finally { module.UnregisterInteractor(pointer); }
        }

        [UnityTest]
        public IEnumerator PanelBlankAndDisabledButton_KeepSeparateTrackedPressTargets()
        {
            Panel.SetPositionAndRotation(new Vector3(0f, 0f, 2f), Quaternion.identity);
            _hud.TrackingAvailable = true;
            _hud.TrackedPose = new Pose(Vector3.zero, Quaternion.identity);
            var background = Panel.Find("PanelBackground");
            var capture = background.GetComponent<XRPanelMoveHandle>();
            var disabled = Panel.Find("Close").GetComponent<Button>();
            disabled.interactable = false;
            var module = _eventSystem.GetComponent<XRUIInputModule>();
            module.enableMouseInput = false;
            yield return null;
            Canvas.ForceUpdateCanvases();

            Vector3 Center(Transform area)
            {
                var rect = (RectTransform)area;
                return rect.TransformPoint(rect.rect.center);
            }

            void PressAt(Vector3 point, GameObject expected, bool shouldDrag)
            {
                var pointer = new TestTrackedPointer(Vector3.zero, point);
                module.RegisterInteractor(pointer);
                try
                {
                    Invoke(module, "DoProcess");
                    Assert.IsTrue(module.GetTrackedDeviceModel(pointer, out TrackedDeviceModel model));
                    Assert.AreSame(expected, model.currentRaycast.gameObject);
                    pointer.Pressed = true;
                    Invoke(module, "DoProcess");
                    Assert.AreEqual(shouldDrag, capture.IsDragging);
                    Assert.AreEqual(shouldDrag, background.GetComponent<Outline>().enabled);
                    pointer.Pressed = false;
                    Invoke(module, "DoProcess");
                    Assert.IsFalse(capture.IsDragging);
                }
                finally { module.UnregisterInteractor(pointer); }
            }

            PressAt(Center(disabled.transform), disabled.gameObject, false);
            var titlePoint = Center(Panel.Find("Researcher Panel"));
            PressAt(titlePoint, background.gameObject, true);
            var panelRect = (RectTransform)Panel;
            PressAt(panelRect.TransformPoint(new Vector3(panelRect.rect.xMax - 5f, 0f)), background.gameObject, true);
            Assert.IsNull(Panel.Find("Move Handle"));
            _hud.GetComponent<XRResearcherPanelLifecycle>().Hide();
            PressAt(titlePoint, null, false);
        }

        [Test]
        public void ParticipantRecoveryChord_ClearsHoverAndRecallsPinnedPanelOnRelease()
        {
            _hud.TrackingAvailable = true;
            _hud.TrackedPose = new Pose(new Vector3(1f, 1.7f, 3f), Quaternion.identity);
            var lifecycle = _hud.GetComponent<XRResearcherPanelLifecycle>();
            var follow = _hud.GetComponent<XRPanelFollow>();
            follow.SetPinned(true, _hud.TrackedPose);
            Panel.position = new Vector3(4f, 2f, 5f);
            var participant = Panel.Find("Participant Mode").GetComponent<Button>();
            var outline = participant.GetComponent<Outline>();
            var hover = new PointerEventData(_eventSystem);
            ExecuteEvents.Execute(participant.gameObject, hover, ExecuteEvents.pointerEnterHandler);
            _eventSystem.SetSelectedGameObject(participant.gameObject);
            Assert.IsTrue(outline.enabled);
            participant.onClick.Invoke();
            Assert.IsFalse(outline.enabled);
            Assert.IsNull(_eventSystem.currentSelectedGameObject);

            void Step(bool x, bool y, float elapsed) =>
                Invoke(lifecycle, "UpdateControllerRecovery", true, x, y, elapsed);
            Step(true, false, 3f);
            Step(true, true, 1f);
            Step(false, false, 0f);
            Assert.IsFalse(lifecycle.ResearcherMode);
            Step(true, true, 2f);
            Step(false, true, 0f);
            Assert.IsFalse(lifecycle.ResearcherMode);
            Step(false, false, 0f);
            Assert.IsTrue(lifecycle.ResearcherMode);
            Assert.IsTrue(follow.Pinned);
            Assert.IsFalse(outline.enabled);
            Assert.IsFalse(lifecycle.InputReady);
            Vector3 recalled = _hud.TrackedPose.position + Vector3.forward * follow.Radius - Vector3.up * .1f;
            Assert.That(Vector3.Distance(Panel.position, recalled), Is.LessThan(.0001f));
            follow.Step(new Pose(Vector3.one, Quaternion.Euler(0, 90, 0)), true, false, 1f);
            Assert.That(Vector3.Distance(Panel.position, recalled), Is.LessThan(.0001f));
        }

        [Test]
        public void LivePanelSettings_ApplyChangedValuesWithoutResettingPoseOrMode_AndDeferDuringCapture()
        {
            var config = ScriptableObject.CreateInstance<SpatialMASConfig>();
            try
            {
                var follow = _hud.GetComponent<XRPanelFollow>();
                var handle = Panel.GetComponentInChildren<XRPanelMoveHandle>(true);
                follow.SetPinned(true, new Pose(Vector3.zero, Quaternion.identity));
                Vector3 position = Panel.position;
                Quaternion rotation = Panel.rotation;
                config.researcherPanelRadius = 1.8f;
                config.researcherPanelAngularDeadZone = 12f;
                config.researcherPanelCatchUpSeconds = .4f;
                Assert.IsTrue(_hud.ApplyPanelSettings(config));
                Assert.AreEqual(1.8f, follow.Radius);
                Assert.AreEqual(12f, follow.AngularDeadZone);
                Assert.AreEqual(.4f, follow.CatchUpSeconds);
                Assert.IsTrue(follow.Pinned);
                Assert.AreEqual(position, Panel.position);
                Assert.AreEqual(rotation, Panel.rotation);
                Assert.IsFalse(_hud.ApplyPanelSettings(config), "Unchanged asset values must not reconfigure the panel.");
                var dragging = typeof(XRPanelMoveHandle).GetField("_dragging", BindingFlags.NonPublic | BindingFlags.Instance);
                dragging.SetValue(handle, true);
                config.researcherPanelRadius = 2.1f;
                _hud.ApplyPanelSettings(config);
                Assert.IsTrue(_hud.HasPendingPanelSettings);
                Assert.AreEqual(1.8f, follow.Radius, "Live radius must not change a captured arc.");
                dragging.SetValue(handle, false);
                Invoke(_hud, "TryApplyPanelSettings");
                Assert.AreEqual(2.1f, follow.Radius);
                Assert.IsFalse(_hud.HasPendingPanelSettings);
                Assert.IsTrue(follow.Pinned);
                Assert.AreEqual(position, Panel.position);
            }
            finally { Object.DestroyImmediate(config); }
        }

        [Test]
        public void LauncherToggle_ClosesVisiblePanelThenRecallsHiddenPanel()
        {
            var lifecycle = _hud.GetComponent<XRResearcherPanelLifecycle>();
            lifecycle.ToggleFromLauncher();
            Assert.IsFalse(lifecycle.Visible);
            Assert.IsFalse(Panel.gameObject.activeSelf);
            lifecycle.ToggleFromLauncher();
            Assert.IsTrue(lifecycle.Visible);
            Assert.IsTrue(Panel.gameObject.activeSelf);
            Assert.IsFalse(Panel.GetComponent<CanvasGroup>().blocksRaycasts);
            lifecycle.ResearcherMode = false;
            lifecycle.ToggleFromLauncher();
            Assert.IsFalse(lifecycle.Visible);
        }

        private XRResearcherPanelLifecycle ConfigureCompanionPanel(bool headset, ScenarioManager scenarios = null)
        {
            // Use the production HUD's platform branch without starting an XR loader or polling hardware.
            _camera.stereoTargetEye = StereoTargetEyeMask.None;
            var adapter = NewObject("Panel Test Platform").AddComponent<XRPlatformAdapter>();
            adapter.enabled = false;
            typeof(XRPlatformAdapter).GetProperty(nameof(XRPlatformAdapter.IsXRHeadsetActive))
                .SetValue(adapter, headset);
            _hud.Initialize(_bus, new SpatialCoordinateMapper(), scenarios, null, adapter,
                null, null, null, _jointRecorder, null);
            _hud.TrackingAvailable = headset;
            _hud.TrackedPose = new Pose(new Vector3(1f, 1.7f, 3f), Quaternion.identity);
            var lifecycle = _hud.GetComponent<XRResearcherPanelLifecycle>();
            lifecycle.SetHeadsetActive(headset);
            Assert.AreEqual(headset, _hud.ReadResearcherView().Headset);
            return lifecycle;
        }

        [Test]
        public void CompanionPanel_SetsVisibilityOnceAndReflectsLocalChanges()
        {
            var lifecycle = ConfigureCompanionPanel(true);
            int transitions = 0;
            lifecycle.VisibilityChanged += _ => transitions++;
            Assert.IsNull(_hud.ApplyResearcherControl("panel", 0));
            Assert.IsNull(_hud.ApplyResearcherControl("panel", 0));
            Assert.AreEqual(1, transitions, "Repeated OSC values must not retrigger the lifecycle.");
            Assert.IsFalse(Panel.gameObject.activeSelf);
            Assert.IsFalse(_hud.ReadResearcherView().Panel);
            Assert.IsFalse(_hud.ReadResearcherView().Participant);

            Assert.IsNull(_hud.ApplyResearcherControl("panel", 1));
            Assert.IsTrue(Panel.gameObject.activeSelf);
            Assert.IsFalse(Panel.GetComponent<CanvasGroup>().blocksRaycasts);
            _hud.TrackingAvailable = false;
            Assert.IsNotEmpty(_hud.ApplyResearcherControl("pinned", 1));
            Assert.IsFalse(_hud.ReadResearcherView().Pinned);
            _hud.TrackingAvailable = true;
            Assert.IsNull(_hud.ApplyResearcherControl("pinned", 1));
            var manualPosition = new Vector3(3f, 1.5f, 5f);
            Panel.position = manualPosition;
            Assert.IsNull(_hud.ApplyResearcherControl("panel", 1));
            Assert.AreEqual(2, transitions);
            Assert.AreEqual(manualPosition, Panel.position, "A duplicate show must not move the panel.");
            Assert.IsNull(_hud.ApplyResearcherControl("recall", 1));
            var follow = _hud.GetComponent<XRPanelFollow>();
            var expected = _hud.TrackedPose.position + Vector3.forward * follow.Radius - .1f * Vector3.up;
            Assert.That(Vector3.Distance(expected, Panel.position), Is.LessThan(.0001f));
            Assert.IsTrue(follow.Pinned && _hud.ReadResearcherView().Pinned);

            Assert.IsNull(_hud.ApplyResearcherControl("tab", 2));
            Assert.IsTrue(Panel.Find("Session Content").gameObject.activeSelf);
            Assert.IsNull(_hud.ApplyResearcherControl("diagnostics", 1));
            Assert.IsTrue(Panel.Find("Session Content/Diagnostics").gameObject.activeSelf);
            Panel.Find("Session Content/Show Diagnostics").GetComponent<Button>().onClick.Invoke();
            Panel.Find("Setup").GetComponent<Button>().onClick.Invoke();
            Panel.Find("Close").GetComponent<Button>().onClick.Invoke();
            var view = _hud.ReadResearcherView();
            Assert.AreEqual(1, view.Tab);
            Assert.IsFalse(view.Diagnostics);
            Assert.IsFalse(view.Panel);
            lifecycle.ToggleFromLauncher();
            Assert.IsTrue(_hud.ReadResearcherView().Panel);
        }

        [Test]
        public void CompanionParticipantMode_BlocksImplicitExitAndKeepsLocalRecoveryAvailable()
        {
            var lifecycle = ConfigureCompanionPanel(true);
            Assert.IsNull(_hud.ApplyResearcherControl("participant", 1));
            Assert.IsTrue(_hud.ReadResearcherView().Participant);
            Assert.IsFalse(_hud.ReadResearcherView().Panel);
            Assert.IsNotEmpty(_hud.ApplyResearcherControl("panel", 1));
            Assert.IsNotEmpty(_hud.ApplyResearcherControl("recall", 1));
            lifecycle.ToggleFromLauncher();
            Assert.IsFalse(lifecycle.ResearcherMode);
            Assert.IsFalse(Panel.gameObject.activeSelf);

            Invoke(lifecycle, "UpdateControllerRecovery", true, true, true, 2f);
            Assert.IsTrue(_hud.ReadResearcherView().Participant, "The chord must be released to recover.");
            Invoke(lifecycle, "UpdateControllerRecovery", true, false, false, 0f);
            Assert.IsFalse(_hud.ReadResearcherView().Participant);
            Assert.IsTrue(_hud.ReadResearcherView().Panel);
            Assert.IsFalse(lifecycle.InputReady);

            Panel.Find("Participant Mode").GetComponent<Button>().onClick.Invoke();
            Assert.IsTrue(_hud.ReadResearcherView().Participant);
            Assert.IsNull(_hud.ApplyResearcherControl("participant", 0));
            Assert.IsTrue(lifecycle.ResearcherMode && Panel.gameObject.activeSelf);
            Assert.IsFalse(lifecycle.InputReady, "Remote recovery must also wait for neutral input.");
        }

        [Test]
        public void CompanionParticipantMode_PreservesHandOutputsAndCurrentRecording()
        {
            var joints = BindJointControls();
            ConfigureCompanionPanel(true);
            Assert.IsNull(_hud.ApplyResearcherControl("skeleton", 1));
            Assert.IsTrue(joints.ShowSkeleton && _hud.ReadResearcherView().Skeleton);
            Assert.IsFalse(joints.RecordEnabled || joints.StreamEnabled || _jointRecorder.IsRecording);
            joints.StreamEnabled = joints.RecordEnabled = true;
            _bus.SetRecordingState(true);
            string session = _jointRecorder.SessionId;
            Assert.IsNull(_hud.ApplyResearcherControl("skeleton", 0));
            Assert.IsFalse(joints.ShowSkeleton);
            Assert.IsTrue(joints.RecordingJoints && joints.StreamEnabled);

            // Hiding the researcher controls must cancel unfinished local actions.
            Panel.Find("Session Content/Start recording").GetComponent<Button>().onClick.Invoke();
            Panel.Find("Session Content/Hand joints/Live/Stream OSC").GetComponent<Toggle>()
                .onValueChanged.Invoke(false);
            Assert.IsNull(_hud.ApplyResearcherControl("participant", 1));
            ProcessControls();
            Assert.IsFalse(joints.ResearcherVisible);
            Assert.IsTrue(joints.RecordingJoints && joints.StreamEnabled);
            Assert.IsNull(_hud.ApplyResearcherControl("participant", 0));
            ProcessControls();
            Assert.IsTrue(joints.ResearcherVisible);
            Assert.IsFalse(joints.ShowSkeleton);
            Assert.IsTrue(joints.RecordingJoints && joints.StreamEnabled);
            Assert.AreEqual(session, _jointRecorder.SessionId);
            _bus.SetRecordingState(false);
        }

        [Test]
        public void CompanionDesktopPanel_RestoresOverlayOnParticipantExit()
        {
            var lifecycle = ConfigureCompanionPanel(false);
            Assert.IsNull(_hud.ApplyResearcherControl("panel", 0));
            Assert.IsFalse(_hud.ShowScreenOverlayOnDesktop || _hud.ReadResearcherView().Panel);
            Assert.IsNull(_hud.ApplyResearcherControl("participant", 1));
            Assert.IsNotEmpty(_hud.ApplyResearcherControl("panel", 1));
            Assert.IsTrue(_hud.ReadResearcherView().Participant);
            Assert.IsNull(_hud.ApplyResearcherControl("participant", 0));
            Assert.IsTrue(_hud.ShowScreenOverlayOnDesktop && _hud.ReadResearcherView().Panel);
            Assert.IsTrue(lifecycle.ResearcherMode);
            Assert.IsFalse(Panel.gameObject.activeSelf, "The stereo world canvas must stay hidden on desktop.");
            _hud.ShowScreenOverlayOnDesktop = false;
            Assert.IsFalse(_hud.ReadResearcherView().Panel);
            Assert.IsNull(_hud.ApplyResearcherControl("panel", 1));
            Assert.IsTrue(_hud.ShowScreenOverlayOnDesktop);
        }

        [Test]
        public void CompanionScenarioControls_ReportLocalChangesAndRejectCleanupDuringRecording()
        {
            BindJointControls();
            var agents = NewObject("Panel Test Agents").AddComponent<AgentManager>();
            agents.Initialize(_bus);
            var scenarios = NewObject("Panel Test Scenarios").AddComponent<ScenarioManager>();
            scenarios.Initialize(_bus, Vector3.zero, agents, null);
            _hud.Initialize(_bus, new SpatialCoordinateMapper(), scenarios, null, null,
                agents, null, null, _jointRecorder, null);
            int resets = 0, clears = 0;
            scenarios.OnScenarioChanged += _ => resets++;
            scenarios.WorldActionExecuted += (action, _) => { if (action == "clear_all") clears++; };

            Assert.IsNull(_hud.ApplyResearcherControl("paused", 1));
            Assert.IsNull(_hud.ApplyResearcherControl("paused", 1));
            Assert.IsNull(_hud.ApplyResearcherControl("agentIds", 1));
            Assert.IsTrue(scenarios.IsPaused && agents.ShowAgentIds);
            scenarios.TogglePause();
            _bus.SetShowAgentIds(false);
            var center = new Vector3(.5f, 1.2f, 2f);
            _bus.SetScenarioCenter(center);
            var view = _hud.ReadResearcherView();
            Assert.IsFalse(view.Paused || view.AgentIds);
            Assert.AreEqual(center, view.Center);

            _bus.SetRecordingState(true);
            Assert.IsNotEmpty(_hud.ApplyResearcherControl("reset", 1));
            Assert.IsNotEmpty(_hud.ApplyResearcherControl("clear", 1));
            Assert.IsTrue(_jointRecorder.IsRecording);
            Assert.AreEqual(0, resets + clears);
            _bus.SetRecordingState(false);
            Assert.IsNull(_hud.ApplyResearcherControl("reset", 1));
            Assert.AreEqual(1, resets);
            Assert.AreEqual(center, scenarios.ActiveScenarioCenter);
            Assert.IsNull(_hud.ApplyResearcherControl("clear", 1));
            Assert.AreEqual(1, clears);
        }

        [Test]
        public void CompanionPlacement_RequiresTrackingAndUsesTheWorldHeadPose()
        {
            var scenarios = NewObject("Tracked placement").AddComponent<ScenarioManager>();
            scenarios.Initialize(_bus, Vector3.zero, null, null);
            ConfigureCompanionPanel(true, scenarios);
            _hud.TrackingAvailable = false;
            Assert.IsNotEmpty(_hud.ApplyResearcherControl("centerAhead", 1));
            Assert.AreEqual(Vector3.zero, scenarios.NextScenarioCenter);
            _hud.TrackingAvailable = true;
            Assert.IsNull(_hud.ApplyResearcherControl("centerAhead", 1));
            Assert.Less(Vector3.Distance(new Vector3(1f, 1.4f, 3.8f), scenarios.NextScenarioCenter), .0001f);
        }

        [Test]
        public void CompanionInvalidRequests_LeaveTheResearcherViewUnchanged()
        {
            ConfigureCompanionPanel(true);
            var before = _hud.ReadResearcherView();
            var position = Panel.position;
            foreach (string flag in new[] { "panel", "participant", "pinned", "paused", "agentIds",
                         "skeleton", "diagnostics", "mode" })
            {
                Assert.IsNotEmpty(_hud.ApplyResearcherControl(flag, -1), flag);
                Assert.IsNotEmpty(_hud.ApplyResearcherControl(flag, 2), flag);
            }
            foreach (string action in new[] { "recall", "reset", "clear", "centerAhead", "referenceAhead", "referenceReset" })
                Assert.IsNotEmpty(_hud.ApplyResearcherControl(action, 0), action);
            Assert.IsNotEmpty(_hud.ApplyResearcherControl("tab", -1));
            Assert.IsNotEmpty(_hud.ApplyResearcherControl("tab", 3));
            Assert.IsNotEmpty(_hud.ApplyResearcherControl("unknown", 1));
            Assert.AreEqual(before, _hud.ReadResearcherView());
            Assert.AreEqual(position, Panel.position);
        }

        [Test]
        public void BraceletHold_CancelsLostEligibilityAndRequiresReleaseBeforeRearming()
        {
            var hold = new BraceletHoldState();
            Assert.IsFalse(hold.Step(true, true, 0.6f));
            Assert.IsFalse(hold.Step(false, true, 0.6f));
            Assert.AreEqual(0f, hold.Elapsed);
            Assert.IsFalse(hold.Step(true, true, 2f));
            Assert.IsFalse(hold.Step(true, false, 0f));
            Assert.IsTrue(hold.Step(true, true, 1f));
            Assert.IsFalse(hold.Step(true, true, 2f));
            hold.Step(true, false, 0f);
            Assert.IsFalse(hold.Step(true, true, 0.5f));
            hold.Step(true, false, 0f);
            Assert.IsFalse(hold.Step(true, true, 0.5f), "Contact exit must reset elapsed time.");
        }

        [Test]
        public void ParticipantMode_HidesPanelCancelsQueuedCommandAndRecoveryOnlyRecalls()
        {
            var lifecycle = _hud.GetComponent<XRResearcherPanelLifecycle>();
            int loads = 0;
            _bus.OnLoadScenario += (_, __) => loads++;
            Panel.Find("Run Content/2 · Swarmalators").GetComponent<Button>().onClick.Invoke();
            lifecycle.ResearcherMode = false;
            Assert.IsFalse(Panel.gameObject.activeSelf);
            Assert.IsFalse(Panel.GetComponent<CanvasGroup>().blocksRaycasts);
            Invoke(_hud, "ProcessDeferredUiActions");
            Assert.AreEqual(0, loads, "Hiding must discard unfinished queued panel commands.");
            _hud.TrackingAvailable = true;
            _hud.TrackedPose = new Pose(new Vector3(2f, 1.7f, -4f), Quaternion.identity);
            lifecycle.RecoverResearcherAccess();
            Assert.IsTrue(lifecycle.ResearcherMode);
            Assert.IsTrue(lifecycle.Visible);
            Assert.IsFalse(Panel.GetComponent<CanvasGroup>().blocksRaycasts, "Recall must wait for release before controls become live.");
            Assert.AreEqual(0, loads);
        }

        [Test]
        public void CloseAndRecall_PreservePanelStateAndRejectParticipantRecall()
        {
            var lifecycle = _hud.GetComponent<XRResearcherPanelLifecycle>();
            lifecycle.SetHeadsetActive(true);
            Vector3 position = Panel.position;
            lifecycle.Hide();
            Assert.IsFalse(Panel.gameObject.activeSelf);
            Assert.AreEqual(position, Panel.position);
            lifecycle.ResearcherMode = false;
            lifecycle.Recall();
            Assert.IsFalse(lifecycle.Visible);
            Assert.AreEqual(position, Panel.position);
        }

        [Test]
        public void PanelBrandAndBracelet_UseStereoMaterialsWithoutCapturingInput()
        {
            var brand = Panel.Find("SpatialMAS").GetComponent<UnityEngine.UI.RawImage>();
            Assert.IsInstanceOf<Texture2D>(brand.texture);
            Assert.AreSame(Resources.Load<Material>("Mat_SpatialMAS_WorldUI"), brand.material);
            Assert.IsFalse(brand.raycastTarget);
            var launcher = _hud.transform.Find("Left Hand Researcher Button");
            var label = launcher.GetComponentInChildren<TMPro.TextMeshProUGUI>(true);
            Assert.IsTrue(label.enableAutoSizing);
            Assert.AreSame(Resources.Load<Material>("Mat_SpatialMAS_WorldUISdf"), label.fontSharedMaterial);
            Assert.IsFalse(label.raycastTarget);
        }

        [Test]
        public void PanelLabels_UseSharedStereoSdfMaterialAndDoNotInterceptPointers()
        {
            Assert.IsEmpty(Panel.GetComponentsInChildren<Text>(true));
            var labels = Panel.GetComponentsInChildren<TMPro.TextMeshProUGUI>(true);
            Assert.That(labels.Length, Is.GreaterThan(20));
            var material = Resources.Load<Material>("Mat_SpatialMAS_WorldUISdf");
            Assert.NotNull(material);
            Assert.IsTrue(material.shader.isSupported);
            Assert.IsTrue(material.enableInstancing);
            foreach (var label in labels)
            {
                Assert.AreSame(material, label.fontSharedMaterial);
                Assert.AreSame(label.font.atlasTexture, material.mainTexture);
                Assert.IsFalse(label.raycastTarget);
            }
        }

        private Transform Panel => _hud.transform.Find("SpatialResearcherWorldCanvas");

        private GameObject NewObject(string name)
        {
            var go = new GameObject(name);
            _objects.Add(go);
            return go;
        }

        private void InitializeHud() => _hud.Initialize(_bus, new SpatialCoordinateMapper(),
            null, null, null, null, null, null, null, null);

        private static void Invoke(object target, string method, params object[] args)
        {
            var declaringType = target is SpatialResearcherHUD ? typeof(SpatialResearcherHUD) : target.GetType();
            declaringType.GetMethod(method, BindingFlags.Instance | BindingFlags.NonPublic).Invoke(target, args);
        }

        private sealed class TestTrackedPointer : IUIInteractor
        {
            private readonly Vector3 _origin;
            private readonly Quaternion _rotation;
            private readonly List<Vector3> _points;
            public bool Pressed;

            public TestTrackedPointer(Vector3 origin, Vector3 target)
            {
                _origin = origin;
                _rotation = Quaternion.LookRotation(target - origin);
                _points = new List<Vector3> { origin, target + (target - origin).normalized };
            }

            public void UpdateUIModel(ref TrackedDeviceModel model)
            {
                model.position = _origin;
                model.orientation = _rotation;
                model.raycastPoints = _points;
                model.raycastLayerMask = ~0;
                model.select = Pressed;
            }

            public bool TryGetUIModel(out TrackedDeviceModel model)
            {
                model = default;
                return false;
            }
        }
    }

    // An explicit pose source keeps these regressions deterministic even when a headset is attached.
    public class TestWorldPanelHud : SpatialResearcherHUD
    {
        public bool TrackingAvailable;
        public Pose TrackedPose;

        protected override bool TryGetWorldHeadPose(out Pose pose)
        {
            pose = TrackedPose;
            return TrackingAvailable;
        }
    }
}
