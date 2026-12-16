using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using NUnit.Framework;
using SpatialMAS.Agents;
using SpatialMAS.Audio;
using SpatialMAS.Core;
using SpatialMAS.Environment;
using SpatialMAS.UI;
using SpatialMAS.XR;
using Unity.XR.CoreUtils;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.InputSystem;
using UnityEngine.InputSystem.LowLevel;
using UnityEngine.InputSystem.XR;
using UnityEngine.TestTools;
using UnityEngine.UI;
using UnityEngine.XR.Interaction.Toolkit;
using UnityEngine.XR.Interaction.Toolkit.Inputs.Readers;
using UnityEngine.XR.Interaction.Toolkit.Interactables;
using UnityEngine.XR.Interaction.Toolkit.Interactors;
using UnityEngine.XR.Interaction.Toolkit.Interactors.Casters;
using UnityEngine.XR.Interaction.Toolkit.UI;

namespace SpatialMAS.Tests.PlayMode
{
    public class XRInteractionRegressionTests
    {
        private readonly List<GameObject> _objects = new List<GameObject>();
        private Mouse _mouse;
        private SyntheticInputScope _inputScope;

        [SetUp]
        public void SetUp() => _inputScope = new SyntheticInputScope();

        private GameObject NewObject(string name)
        {
            var go = new GameObject(name);
            _objects.Add(go);
            return go;
        }

        [TearDown]
        public void TearDown()
        {
            if (_mouse != null) InputSystem.RemoveDevice(_mouse);
            _mouse = null;
            foreach (var go in _objects) if (go != null) Object.DestroyImmediate(go);
            _objects.Clear();
            _inputScope.Dispose();
        }

        [Test]
        public void ListenerOverride_MovesTheSoleEnabledListenerAndIgnoresCalibration()
        {
            var bus = new SimulationCommandBus();
            var head = NewObject("Head");
            head.AddComponent<Camera>();
            var headListener = head.AddComponent<AudioListener>();
            var proxy = NewObject("Proxy").AddComponent<AudioListenerProxy>();
            proxy.Initialize(bus, head.transform, true);
            Assert.IsFalse(headListener.enabled);
            Assert.IsTrue(proxy.GetComponent<AudioListener>().enabled);
            bus.SetListenerLockedToHead(false);
            bus.SetListenerPositionUnity(new Vector3(2, 3, 4));
            Assert.AreEqual(new Vector3(2, 3, 4), proxy.GetComponent<AudioListener>().transform.position);
            var reference = NewObject("Reference").AddComponent<SpatialCalibrationReference>();
            reference.Initialize(bus, Vector3.zero, Quaternion.identity, true, false);
            bus.SetCalibrationPose(Vector3.one, Quaternion.Euler(0, 90, 0));
            Assert.AreEqual(new Vector3(2, 3, 4), proxy.transform.position);
            bus.SetListenerLockedToHead(true);
            var position = proxy.transform.position;
            bus.SetCalibrationPose(Vector3.one * 3f, Quaternion.identity);
            Assert.AreEqual(position, proxy.transform.position);
        }

        [Test]
        public void TrackingPose_UsesMovedRotatedAndScaledCameraOffset()
        {
            var offset = NewObject("Tracking Origin").transform;
            offset.SetPositionAndRotation(new Vector3(4f, 1f, -2f), Quaternion.Euler(0f, 90f, 0f));
            offset.localScale = Vector3.one * 2f;
            Pose pose = XRInteractionRigSetup.TrackingPoseToWorld(new Pose(Vector3.forward, Quaternion.Euler(0f, 30f, 0f)), offset);
            Assert.That(Vector3.Distance(pose.position, new Vector3(6f, 1f, -2f)), Is.LessThan(0.0001f));
            Assert.That(Quaternion.Angle(pose.rotation, Quaternion.Euler(0f, 120f, 0f)), Is.LessThan(0.001f));
        }

        [Test]
        public void ExistingFallbackRig_GainsBoundHeadTrackingAndBothNearFarPinchInteractors()
        {
            var rigGo = NewObject("XR Origin");
            rigGo.SetActive(false);
            var origin = rigGo.AddComponent<XROrigin>();
            var offset = new GameObject("Camera Offset");
            offset.transform.SetParent(rigGo.transform, false);
            origin.CameraFloorOffsetObject = offset;
            var cameraObject = new GameObject("Head Camera");
            cameraObject.transform.SetParent(offset.transform, false);
            var camera = cameraObject.AddComponent<Camera>();
            origin.Camera = camera;
            cameraObject.AddComponent<TrackedPoseDriver>();
            XRInteractionRigSetup.ConfigureHeadTracking(camera);
            XRInteractionRigSetup.EnsureHandInteractors(camera);
            XRInteractionRigSetup.EnsureHandInteractors(camera);
            var driver = camera.GetComponent<TrackedPoseDriver>();
            Assert.AreEqual("<XRHMD>/centerEyePosition", driver.positionInput.action.bindings[0].path);
            Assert.AreEqual("<XRHMD>/centerEyeRotation", driver.rotationInput.action.bindings[0].path);
            Assert.AreEqual("<XRHMD>/trackingState", driver.trackingStateInput.action.bindings[0].path);
            var interactors = rigGo.GetComponentsInChildren<NearFarInteractor>(true);
            Assert.AreEqual(2, interactors.Length);
            foreach (var interactor in interactors)
            {
                Assert.AreEqual(XRInputButtonReader.InputSourceMode.ObjectReference, interactor.selectInput.inputSourceMode);
                Assert.IsInstanceOf<XRHandPinchHysteresis>(interactor.selectInput.GetObjectReference());
                Assert.IsInstanceOf<XRHandUISelectReader>(interactor.uiPressInput.GetObjectReference());
                Assert.AreEqual(UnityEngine.XR.Interaction.Toolkit.Attachment.InteractorFarAttachMode.Near, interactor.farAttachMode);
                Assert.IsTrue(interactor.enableUIInteraction);
                var visual = interactor.GetComponentInChildren<UnityEngine.XR.Interaction.Toolkit.Interactors.Visuals.CurveVisualController>(true);
                Assert.NotNull(visual.lineRenderer.sharedMaterial);
                Assert.AreEqual("Universal Render Pipeline/Particles/Unlit", visual.lineRenderer.sharedMaterial.shader.name);
                Assert.AreSame(visual.baseLineMaterial, visual.lineRenderer.sharedMaterial);
                Assert.IsFalse(visual.swapMaterials, "State changes must not restore a legacy ray shader.");
                Assert.AreEqual(QueryTriggerInteraction.Collide, ((SphereInteractionCaster)interactor.nearInteractionCaster).physicsTriggerInteraction);
                Assert.AreEqual(QueryTriggerInteraction.Collide, ((CurveInteractionCaster)interactor.farInteractionCaster).raycastTriggerInteraction);
            }
        }

        [Test]
        public void DistanceRayFeedback_HidesEmptySpaceNearMissContactAndHeldObjects()
        {
            var manager = NewObject("Ray feedback manager").AddComponent<XRInteractionManager>();
            var hand = NewObject("Ray feedback hand");
            hand.SetActive(false);
            hand.AddComponent<SphereInteractionCaster>();
            hand.AddComponent<CurveInteractionCaster>();
            hand.AddComponent<UnityEngine.XR.Interaction.Toolkit.Attachment.InteractionAttachController>();
            var interactor = hand.AddComponent<NearFarInteractor>();
            interactor.interactionManager = manager;
            interactor.enableUIInteraction = false;
            hand.SetActive(true);
            var cube = NewObject("Ray feedback cube");
            cube.AddComponent<BoxCollider>().size = Vector3.one * 0.1f;
            cube.AddComponent<Rigidbody>().isKinematic = true;
            var grab = cube.AddComponent<XRGrabInteractable>();
            grab.interactionManager = manager;
            Assert.IsFalse(XRTrackedHandInteractor.ShouldShowRayFeedback(interactor, Vector3.zero));
            cube.transform.position = Vector3.forward * 0.5f;
            Physics.SyncTransforms();
            manager.HoverEnter((IXRHoverInteractor)interactor, grab);
            Assert.IsTrue(XRTrackedHandInteractor.ShouldShowRayFeedback(interactor, Vector3.zero));
            foreach (float distance in new[] { 0.26f, 0.1f, 0.02f })
            {
                cube.transform.position = Vector3.forward * distance;
                Physics.SyncTransforms();
                Assert.IsFalse(XRTrackedHandInteractor.ShouldShowRayFeedback(interactor, Vector3.zero),
                    "Surface distance, not object-center distance, determines far-pick eligibility.");
            }
            cube.transform.position = Vector3.forward * 0.5f;
            Physics.SyncTransforms();
            interactor.enableFarCasting = false;
            Assert.IsFalse(XRTrackedHandInteractor.ShouldShowRayFeedback(interactor, Vector3.zero));
            interactor.enableFarCasting = true;
            manager.SelectEnter((IXRSelectInteractor)interactor, grab);
            Assert.IsFalse(XRTrackedHandInteractor.ShouldShowRayFeedback(interactor, Vector3.zero));
            manager.SelectExit((IXRSelectInteractor)interactor, grab);
            manager.HoverExit((IXRHoverInteractor)interactor, grab);
            Assert.IsFalse(XRTrackedHandInteractor.ShouldShowRayFeedback(interactor, Vector3.zero));
        }

        [Test]
        public void PrefabWithExistingGrabInteractable_RegistersGrabLifecycle()
        {
            var go = NewObject("Prefab Agent");
            go.AddComponent<SphereCollider>();
            go.AddComponent<Rigidbody>().isKinematic = true;
            var grab = go.AddComponent<XRGrabInteractable>();
            var agent = go.AddComponent<AgentEntity>();
            agent.Configure(7, AgentShapeType.Cube, AgentMovementMode.Teleport, 0.1f, new SimulationCommandBus());
            grab.selectEntered.Invoke(new SelectEnterEventArgs());
            Assert.IsTrue(agent.IsGrabbedByUser);
            grab.selectExited.Invoke(new SelectExitEventArgs());
            Assert.IsFalse(agent.IsGrabbedByUser);
        }

        [Test]
        public void TriggerCollider_RegistersForExistingInteractableAndPooledReuse()
        {
            var manager = NewObject("Interaction Manager").AddComponent<XRInteractionManager>();
            var go = NewObject("Trigger Agent");
            var collider = go.AddComponent<SphereCollider>();
            collider.isTrigger = true;
            go.AddComponent<Rigidbody>().isKinematic = true;
            var grab = go.AddComponent<XRGrabInteractable>();
            grab.interactionManager = manager;
            Assert.IsEmpty(grab.colliders, "XRI excludes triggers from automatic discovery.");
            var agent = go.AddComponent<AgentEntity>();
            var bus = new SimulationCommandBus();
            agent.Configure(7, AgentShapeType.Cube, AgentMovementMode.Teleport, 0.07f, bus);
            AssertColliderMapped(manager, grab, collider);

            agent.SetInteractable(false);
            Assert.IsFalse(manager.TryGetInteractableForCollider(collider, out IXRInteractable _));
            agent.SetInteractable(true);
            agent.SetInteractable(true);
            AssertColliderMapped(manager, grab, collider);
            Assert.AreEqual(1, grab.colliders.Count, "Repeated setup must not duplicate the collider.");

            agent.ResetForPool();
            Assert.IsFalse(manager.TryGetInteractableForCollider(collider, out IXRInteractable _));
            go.SetActive(true);
            agent.Configure(8, AgentShapeType.Sphere, AgentMovementMode.Teleport, 0.06f, bus);
            Assert.IsFalse(manager.TryGetInteractableForCollider(collider, out IXRInteractable _));
            agent.Configure(9, AgentShapeType.Cube, AgentMovementMode.Teleport, 0.07f, bus);
            AssertColliderMapped(manager, grab, collider);
            Assert.AreEqual(1, grab.colliders.Count);
        }

        [UnityTest]
        public IEnumerator NearPinch_GrabsMovesAndReleasesTriggerCube() => GrabTriggerCube(false);

        [UnityTest]
        public IEnumerator FarPinch_GrabsMovesAndReleasesTriggerCube() => GrabTriggerCube(true);

        [Test]
        public void PhysicalHandSurfaceFilter_RejectsNearMissHaloAndAllowsContactOrFarPinch()
        {
            var origin = NewObject("Tracking Origin").transform;
            var reader = NewObject("Physical Pinch").AddComponent<XRHandPinchHysteresis>();
            reader.ConfigureTrackingOrigin(origin);
            Invoke(reader, "EvaluatePhysicalSample", Pose.identity, Vector3.zero, Vector3.right * 0.02f,
                Vector3.one, Vector3.zero, Vector3.zero, false, false, 1f / 90f);
            var hand = NewObject("Inactive Hand");
            hand.SetActive(false);
            var interactor = hand.AddComponent<NearFarInteractor>();
            hand.AddComponent<XRTrackedHandInteractor>().Configure(reader, origin, interactor, null, null);
            var agent = NewObject("Cube").AddComponent<AgentEntity>();
            agent.Configure(7, AgentShapeType.Cube, AgentMovementMode.Teleport, 0.07f, new SimulationCommandBus());
            var grab = agent.GetComponent<XRGrabInteractable>();
            agent.PlaceImmediately(new Vector3(0.15f, 0f, 0f));
            Physics.SyncTransforms();
            Assert.IsFalse(agent.Process((IXRSelectInteractor)interactor, grab), "A pinch 10 cm from the surface cannot grab through the ray.");
            agent.PlaceImmediately(new Vector3(0.065f, 0f, 0f));
            Physics.SyncTransforms();
            Assert.IsTrue(agent.Process((IXRSelectInteractor)interactor, grab));
            agent.PlaceImmediately(new Vector3(0.9f, 0f, 0f));
            Physics.SyncTransforms();
            Assert.IsTrue(agent.Process((IXRSelectInteractor)interactor, grab));
        }

        private IEnumerator GrabTriggerCube(bool far)
        {
            var manager = NewObject("Interaction Manager").AddComponent<XRInteractionManager>();
            var rigGo = NewObject("XR Origin");
            rigGo.SetActive(false);
            var origin = rigGo.AddComponent<XROrigin>();
            // The synthetic hand and cube are placed at the same absolute height. A connected
            // Device/Unbounded runtime can otherwise raise just the hand when XROrigin starts.
            origin.CameraYOffset = 0f;
            var offset = new GameObject("Camera Offset");
            offset.transform.SetParent(rigGo.transform, false);
            origin.CameraFloorOffsetObject = offset;
            var cameraObject = new GameObject("Head Camera");
            cameraObject.transform.SetParent(offset.transform, false);
            var camera = cameraObject.AddComponent<Camera>();
            camera.enabled = false;
            origin.Camera = camera;
            XRInteractionRigSetup.EnsureHandInteractors(camera);
            // Exercise the generated rig without depending on attached hardware or real hand poses.
            foreach (var driver in rigGo.GetComponentsInChildren<XRTrackedHandInteractor>(true)) driver.enabled = false;
            foreach (var reader in rigGo.GetComponentsInChildren<XRHandPinchHysteresis>(true)) reader.enabled = false;
            foreach (var visual in rigGo.GetComponentsInChildren<XRHandSkeletonVisual>(true)) visual.enabled = false;
            var interactors = rigGo.GetComponentsInChildren<NearFarInteractor>(true);
            var interactor = interactors[0];
            interactors[1].enabled = false;
            interactor.interactionManager = manager;
            interactor.enableUIInteraction = false;
            var pinch = new XRInputButtonReader("Test Pinch", inputSourceMode: XRInputButtonReader.InputSourceMode.ManualValue);
            interactor.selectInput = pinch;
            interactor.transform.position = new Vector3(0f, 1.2f, 0f);
            rigGo.SetActive(true);

            var bus = new SimulationCommandBus();
            var clicks = new List<int>();
            int movedEvents = 0;
            bus.OnAgentControlClickEvent += (_, __, state) => clicks.Add(state);
            bus.OnAgentMovedByUserUnity += (_, __) => movedEvents++;
            var agent = NewObject("Trigger Cube").AddComponent<AgentEntity>();
            agent.Configure(7, AgentShapeType.Cube, AgentMovementMode.Teleport, 0.07f, bus);
            var grab = agent.GetComponent<XRGrabInteractable>();
            grab.interactionManager = manager;
            float firstSelectionDistance = float.PositiveInfinity;
            grab.selectEntered.AddListener(_ => firstSelectionDistance = Vector3.Distance(
                agent.transform.position, interactor.GetAttachTransform(grab).position));
            agent.PlaceImmediately(new Vector3(0f, 1.2f, far ? 0.9f : 0.05f));
            Physics.SyncTransforms();
            yield return null;
            yield return null;
            Assert.IsTrue(interactor.interactablesHovered.Contains(grab),
                $"The generated caster at {interactor.transform.position} must discover the trigger cube at {agent.transform.position}.");

            pinch.QueueManualState(true, 1f);
            yield return null;
            Assert.IsTrue(agent.IsGrabbedByUser);
            Assert.IsTrue(interactor.interactablesSelected.Contains(grab));
            if (far)
            {
                Assert.That(firstSelectionDistance, Is.LessThan(0.0001f), "Far selection must summon in the selection event itself.");
                Assert.That(Vector3.Distance(agent.transform.position, interactor.GetAttachTransform(grab).position), Is.LessThan(0.0001f));
            }
            // Region is published on the following manager update. Placement above must already
            // be correct in the first selected frame, independently of that delayed notification.
            yield return null;
            Assert.AreEqual(NearFarInteractor.Region.Near, interactor.selectionRegion.Value);
            Assert.IsFalse(grab.smoothPosition);
            Assert.IsFalse(grab.smoothRotation);
            Assert.AreEqual(0f, grab.attachEaseInTime);
            Vector3 start = agent.transform.position;
            interactor.transform.position += Vector3.right * 0.2f;
            for (int frame = 0; frame < 8; frame++) yield return null;
            Assert.That(agent.transform.position.x - start.x, Is.GreaterThan(0.03f), "A selected cube must follow hand movement.");
            Assert.That(movedEvents, Is.GreaterThan(0), "Grab movement must reach the telemetry/OSC bus.");

            pinch.QueueManualState(false, 0f);
            yield return null;
            Assert.IsFalse(agent.IsGrabbedByUser);
            Assert.IsFalse(interactor.hasSelection);
            CollectionAssert.AreEqual(new[] { 1, 0 }, clicks);
        }

        private static void AssertColliderMapped(XRInteractionManager manager, XRGrabInteractable grab, Collider collider)
        {
            Assert.Contains(collider, grab.colliders);
            Assert.IsTrue(collider.isTrigger, "Agent motion must retain trigger-only collision behavior.");
            Assert.IsTrue(manager.TryGetInteractableForCollider(collider, out IXRInteractable mapped));
            Assert.AreSame(grab, mapped);
        }

        [Test]
        public void WorldPanel_HasTrackedUIControlsAndScenarioButtonRoutesThroughBus()
        {
            var bus = new SimulationCommandBus();
            int requestedScenario = -1;
            ScenarioLayout requestedLayout = ScenarioLayout.Compact;
            Vector3 requestedCenter = Vector3.zero;
            bus.OnLoadScenario += (scenario, _) => requestedScenario = scenario;
            bus.OnSetScenarioLayout += layout => requestedLayout = layout;
            bus.OnSetScenarioCenter += center => requestedCenter = center;
            var camera = NewObject("Reference Placement Camera").AddComponent<Camera>();
            camera.tag = "MainCamera";
            camera.transform.position = new Vector3(2f, 1f, 0f);
            var reference = NewObject("Reference").AddComponent<SpatialCalibrationReference>();
            reference.Initialize(bus, Vector3.zero, Quaternion.identity, true, false);
            var hud = NewObject("HUD").AddComponent<SpatialResearcherHUD>();
            hud.Initialize(bus, new SpatialCoordinateMapper(), null, null, null, null, null, null, null, null, null, reference);
            var panel = hud.transform.Find("SpatialResearcherWorldCanvas");
            Assert.NotNull(panel.GetComponent<TrackedDeviceGraphicRaycaster>());
            Assert.NotNull(EventSystem.current.GetComponent<XRUIInputModule>());
            var sliders = panel.GetComponentsInChildren<Slider>(true);
            Assert.AreEqual(1, sliders.Length, "Only the replay timeline may use a slider. World scale stays fixed.");
            Assert.AreSame(panel.Find("Session Content/Hand joints/Replay/Playback/Scrub"), sliders[0].transform);
            Assert.NotNull(FindWorldButton(panel, "Reference Show / Hide"));
            Assert.NotNull(FindWorldButton(panel, "Reference Lock / Unlock"));
            var setup = panel.Find("Setup Content");
            Assert.NotNull(setup.Find("Spawn Next Scenario Here"));
            setup.Find("Next: Room Layout").GetComponent<Button>().onClick.Invoke();
            setup.Find("Spawn Next Scenario Here").GetComponent<Button>().onClick.Invoke();
            FindWorldButton(panel, "Reference Show / Hide").onClick.Invoke();
            Invoke(hud, "ProcessDeferredUiActions");
            Assert.AreEqual(ScenarioLayout.RoomScale, requestedLayout);
            Assert.That(Vector3.Distance(requestedCenter, new Vector3(2f, 0.7f, 0.8f)), Is.LessThan(0.0001f));
            Assert.IsFalse(reference.Visible);
            Assert.AreEqual(Vector3.zero, reference.Snapshot.Position, "Next spawn placement cannot move the reference.");
            FindWorldButton(panel, "Reference Lock / Unlock").onClick.Invoke();
            Invoke(hud, "ProcessDeferredUiActions");
            Assert.IsTrue(reference.Locked);
            Assert.IsFalse(setup.Find("Place Reference Ahead").GetComponent<Button>().interactable);
            setup.Find("Place Reference Ahead").GetComponent<Button>().onClick.Invoke();
            Invoke(hud, "ProcessDeferredUiActions");
            Assert.AreEqual(Vector3.zero, reference.Snapshot.Position, "A locked reference must reject UI placement.");
            FindWorldButton(panel, "Reference Lock / Unlock").onClick.Invoke();
            Invoke(hud, "ProcessDeferredUiActions");
            setup.Find("Place Reference Ahead").GetComponent<Button>().onClick.Invoke();
            FindWorldButton(panel, "Reference Move / Rotate").onClick.Invoke();
            setup.Find("Reference Rotation/+90°").GetComponent<Button>().onClick.Invoke();
            Invoke(hud, "ProcessDeferredUiActions");
            Assert.That(Vector3.Distance(reference.Snapshot.Position, requestedCenter), Is.LessThan(0.0001f));
            Assert.That(Quaternion.Angle(reference.Snapshot.Rotation, Quaternion.Euler(0, 90, 0)), Is.LessThan(0.001f));
            var button = panel.Find("Run Content/5 · Self-Assembly").GetComponent<Button>();
            button.onClick.Invoke();
            Invoke(hud, "ProcessDeferredUiActions");
            Assert.AreEqual(-1, requestedScenario);
            panel.Find("Clear Confirmation/Confirmation backdrop/Confirm").GetComponent<Button>().onClick.Invoke();
            Invoke(hud, "ProcessDeferredUiActions");
            Assert.AreEqual(5, requestedScenario);
        }

        [Test]
        public void MousePresses_ReleaseForNonGrabbableAgentsAndRightButtonDrags()
        {
            var bus = new SimulationCommandBus();
            var events = new List<string>();
            bus.OnAgentControlClickEvent += (id, button, state) => events.Add($"{id}:{button}:{state}");
            var rig = CreateDesktopRig(bus, out var camera);
            var agent = CreateAgent(bus, AgentShapeType.Sphere, new Vector3(0f, 0f, 3f));
            var boundary = NewObject("Transparent Arena Boundary");
            boundary.transform.position = agent.transform.position;
            var collider = boundary.AddComponent<SphereCollider>();
            collider.isTrigger = true;
            collider.radius = 1.5f;
            Physics.SyncTransforms();
            Vector2 pointer = camera.WorldToScreenPoint(agent.transform.position);
            ProcessMouse(rig, new MouseState { position = pointer }.WithButton(MouseButton.Left));
            ProcessMouse(rig, new MouseState { position = pointer });
            ProcessMouse(rig, new MouseState { position = pointer }.WithButton(MouseButton.Right));
            ProcessMouse(rig, new MouseState { position = pointer + Vector2.right * 40f });
            CollectionAssert.AreEqual(new[] { "7:0:1", "7:0:0", "7:1:1", "7:1:0" }, events);
            ProcessMouse(rig, new MouseState { position = pointer }.WithButton(MouseButton.Right));
            rig.enabled = false;
            Assert.AreEqual("7:1:0", events[events.Count - 1]);
        }

        [Test]
        public void MouseGrab_OffCenterSurfaceHitDoesNotMoveUntilPointerMoves()
        {
            var bus = new SimulationCommandBus();
            var rig = CreateDesktopRig(bus, out var camera);
            var agent = CreateAgent(bus, AgentShapeType.Cube, new Vector3(1f, 0f, 3f));
            Vector3 original = agent.transform.position;
            Vector2 pointer = camera.WorldToScreenPoint(original);
            ProcessMouse(rig, new MouseState { position = pointer }.WithButton(MouseButton.Left));
            Assert.IsTrue(agent.IsGrabbedByUser);
            Assert.IsNull(rig.transform.Find("Desktop Drag Cue"));
            Assert.That(Vector3.Distance(original, agent.transform.position), Is.LessThan(0.0001f));
            ProcessMouse(rig, new MouseState { position = pointer });
            Assert.IsFalse(agent.IsGrabbedByUser);
        }

        [TestCase(false)]
        [TestCase(true)]
        public void MouseSphereDrag_ShowsPlaneCueUntilReleaseOrTargetLoss(bool forceGrab)
        {
            var bus = new SimulationCommandBus();
            var rig = CreateDesktopRig(bus, out var camera);
            var agent = CreateAgent(bus, AgentShapeType.Sphere, new Vector3(0f, 0f, 3f));
            agent.SetInteractable(!forceGrab);
            Vector2 pointer = camera.WorldToScreenPoint(agent.transform.position);
            Keyboard keyboard = forceGrab ? InputSystem.AddDevice<Keyboard>() : null;
            try
            {
                if (keyboard != null) InputSystem.QueueStateEvent(keyboard, new KeyboardState(Key.LeftAlt));
                ProcessMouse(rig, new MouseState { position = pointer }.WithButton(MouseButton.Left), keyboard);
                var cue = rig.transform.Find("Desktop Drag Cue");
                Assert.IsNotNull(cue);
                Assert.IsTrue(cue.gameObject.activeSelf);
                Assert.IsNull(cue.GetComponentInChildren<Collider>());
                Assert.That(Vector3.Angle(cue.forward, camera.transform.forward), Is.LessThan(0.01f));

                if (forceGrab)
                {
                    agent.gameObject.SetActive(false);
                    ProcessMouse(rig, new MouseState { position = pointer }.WithButton(MouseButton.Left), keyboard);
                }
                else
                    ProcessMouse(rig, new MouseState { position = pointer });
                Assert.IsFalse(cue.gameObject.activeSelf);
            }
            finally
            {
                if (keyboard != null) InputSystem.RemoveDevice(keyboard);
            }
        }

        [TestCase(true)]
        [TestCase(false)]
        public void MouseFacePlaneDrag_LocksClickedCubeAxisAndBlocksModeChanges(bool topFace)
        {
            var bus = new SimulationCommandBus();
            var rig = CreateDesktopRig(bus, out var camera);
            Vector3 center = new Vector3(0f, 0f, 3f);
            var agent = CreateAgent(bus, AgentShapeType.Cube, center);
            rig.EnableDesktopOverview(center);
            Assert.IsTrue(rig.IsOrthographic && rig.UsesFacePlane);
            Quaternion angle = Quaternion.Euler(topFace ? 65f : 10f, 0f, 0f);
            camera.transform.SetPositionAndRotation(center - angle * Vector3.forward * 8f, angle);
            Vector2 pointer = camera.WorldToScreenPoint(center);
            ProcessMouse(rig, new MouseState { position = pointer });
            var cue = rig.transform.Find("Desktop Drag Cue");
            Assert.IsNotNull(cue);
            Vector3 expectedNormal = topFace ? Vector3.up : Vector3.back;
            Assert.That(Vector3.Angle(-cue.forward, expectedNormal), Is.LessThan(0.01f));
            ProcessMouse(rig, new MouseState { position = pointer }.WithButton(MouseButton.Left));
            Assert.IsTrue(agent.IsGrabbedByUser);
            Assert.That(Vector3.Distance(agent.transform.position, center), Is.LessThan(0.0001f));
            rig.SetOrthographic(false);
            rig.SetFacePlaneMode(false);
            Assert.IsTrue(rig.IsOrthographic && rig.UsesFacePlane);
            ProcessMouse(rig, new MouseState { position = pointer + new Vector2(30f, 25f), scroll = new Vector2(0f, 120f) }.WithButton(MouseButton.Left));
            Assert.That(Vector3.Distance(agent.transform.position, center), Is.GreaterThan(0.01f));
            Assert.That(Vector3.Dot(agent.transform.position - center, expectedNormal), Is.EqualTo(0f).Within(0.0001f));
            Assert.That(Vector3.Angle(-cue.forward, expectedNormal), Is.LessThan(0.01f));
            ProcessMouse(rig, new MouseState { position = pointer });
            Assert.IsFalse(agent.IsGrabbedByUser);
            rig.SetFacePlaneMode(false);
            rig.SetOrthographic(false);
            Assert.IsFalse(rig.IsOrthographic || rig.UsesFacePlane);
        }

        [TestCase(false)]
        [TestCase(true)]
        public void MouseBoundaryDrag_CueFollowsOffsetDiamondAndHidesOnDisable(bool facePlane)
        {
            var bus = new SimulationCommandBus();
            var rig = CreateDesktopRig(bus, out var camera);
            rig.SetFacePlaneMode(facePlane);
            var center = new Vector3(0f, 0f, 3f);
            var offset = new Vector3(0.25f, 0.15f, 0f);
            var boundary = NewObject("Boundary").AddComponent<BoundaryManager>();
            boundary.Initialize(bus, null);
            bus.AddBoundaryUnity(1, AgentShapeType.Sphere, center, 1f);
            bus.SetBoundaryHandleOffsetUnity(1, offset);
            bus.ConfigureBoundaryHandle(1, BoundaryHandleShape.Diamond, 0.2f, Color.green);
            var handle = boundary.ActiveBoundaries[1].Handle;
            Assert.AreEqual(Vector3.one, handle.GetComponentInChildren<MeshFilter>().sharedMesh.bounds.size);
            Assert.AreEqual(Vector3.one * 0.2f, handle.GetComponentInChildren<MeshRenderer>().bounds.size);
            Physics.SyncTransforms();
            Vector2 pointer = camera.WorldToScreenPoint(handle.transform.position);
            ProcessMouse(rig, new MouseState { position = pointer }.WithButton(MouseButton.Left));
            var cue = rig.transform.Find("Desktop Drag Cue");
            Assert.IsNotNull(cue);
            Assert.IsTrue(cue.gameObject.activeSelf);
            Assert.AreEqual(Vector3.one * 0.2f, cue.localScale);
            camera.transform.rotation = Quaternion.Euler(0f, 5f, 0f);
            ProcessMouse(rig, new MouseState { position = pointer + Vector2.right * 30f }.WithButton(MouseButton.Left));
            Assert.That(Vector3.Distance(cue.position, handle.transform.position), Is.LessThan(0.0001f));
            Assert.That(Vector3.Distance(cue.position, boundary.ActiveBoundaries[1].CenterUnity + offset), Is.LessThan(0.0001f));
            Vector3 expectedForward = facePlane ? Vector3.forward : camera.transform.forward;
            Assert.That(Vector3.Angle(cue.forward, expectedForward), Is.LessThan(0.01f));
            rig.enabled = false;
            Assert.IsFalse(cue.gameObject.activeSelf);
        }

        [Test]
        public void CalibrationRotation_UsesSelectedAxesAndRetainsOriginWhenHidden()
        {
            var reference = NewObject("Calibration").AddComponent<SpatialCalibrationReference>();
            var position = new Vector3(2f, 1f, 3f);
            var initial = Quaternion.Euler(0f, 30f, 0f);
            reference.Initialize(new SimulationCommandBus(), position, initial, false, false);
            var grab = reference.GetComponent<XRGrabInteractable>();
            Assert.IsTrue(grab.trackPosition);
            Assert.IsFalse(grab.trackRotation);
            Assert.IsFalse(grab.enabled);

            reference.SetManipulation(true, false, 0);
            Assert.IsFalse(grab.trackPosition);
            Assert.IsTrue(grab.trackRotation);
            Assert.IsTrue(reference.TryRotateStep(90));
            var localResult = reference.Snapshot.Rotation;
            Assert.That(Quaternion.Angle(initial * Quaternion.AngleAxis(90, Vector3.right), localResult), Is.LessThan(0.05f));
            Assert.IsTrue(reference.TryRotateStep(-90));
            reference.SetManipulation(true, true, 0);
            Assert.IsTrue(reference.TryRotateStep(90));
            Assert.That(Quaternion.Angle(Quaternion.AngleAxis(90, Vector3.right) * initial, reference.Snapshot.Rotation), Is.LessThan(0.05f));
            Assert.That(Quaternion.Angle(localResult, reference.Snapshot.Rotation), Is.GreaterThan(10f));
            Assert.AreEqual(position, reference.Snapshot.Position);
            Assert.IsTrue(reference.TryResetRotation());
            Assert.That(Quaternion.Angle(initial, reference.Snapshot.Rotation), Is.LessThan(0.05f));
            Assert.AreEqual(position, reference.Snapshot.Position);
            reference.Visible = true;
            Assert.IsTrue(grab.enabled);
            reference.Locked = true;
            Assert.IsFalse(grab.enabled);
            Assert.IsFalse(reference.TryRotateStep(-90));
            Assert.IsFalse(reference.TryResetRotation());
        }

        [Test]
        public void MouseCalibrationRing_RotatesInPlaceAndStopsWhenLocked()
        {
            var bus = new SimulationCommandBus();
            var rig = CreateDesktopRig(bus, out var camera);
            var reference = NewObject("Reference").AddComponent<SpatialCalibrationReference>();
            var center = new Vector3(0f, 0f, 3f);
            reference.Initialize(bus, center, Quaternion.identity, true, false);
            rig.SetCalibrationReference(reference);
            reference.SetDesktopRings(true);
            reference.SetManipulation(true, true, 2);
            Physics.SyncTransforms();
            Vector2 start = camera.WorldToScreenPoint(center + Vector3.right * 0.19f);
            Vector2 end = camera.WorldToScreenPoint(center + Vector3.up * 0.19f);
            ProcessMouse(rig, new MouseState { position = start }.WithButton(MouseButton.Left));
            Assert.IsTrue(rig.IsDraggingObject);
            ProcessMouse(rig, new MouseState { position = end }.WithButton(MouseButton.Left));
            Assert.AreEqual(center, reference.Snapshot.Position);
            Assert.That(Quaternion.Angle(reference.Snapshot.Rotation, Quaternion.Euler(0, 0, 90)), Is.LessThan(0.05f));
            reference.Locked = true;
            ProcessMouse(rig, new MouseState { position = start }.WithButton(MouseButton.Left));
            Assert.IsFalse(rig.IsDraggingObject);
            Assert.That(Quaternion.Angle(reference.Snapshot.Rotation, Quaternion.Euler(0, 0, 90)), Is.LessThan(0.05f));
        }

        [Test]
        public void MouseReferenceDrag_ChangesOnlyReferenceAndHonorsVisibilityAndLock()
        {
            var bus = new SimulationCommandBus();
            int agentEvents = 0;
            bus.OnAgentControlClickEvent += (_, __, ___) => agentEvents++;
            var rig = CreateDesktopRig(bus, out var camera);
            var reference = NewObject("Reference").AddComponent<SpatialCalibrationReference>();
            reference.Initialize(bus, new Vector3(0.2f, 0.1f, 3f), Quaternion.identity, true, false);
            Vector3 initial = reference.Snapshot.Position;
            Vector2 pointer = camera.WorldToScreenPoint(initial);
            Physics.SyncTransforms();
            ProcessMouse(rig, new MouseState { position = pointer }.WithButton(MouseButton.Left));
            Assert.IsTrue(rig.IsDraggingObject);
            Assert.That(Vector3.Distance(initial, reference.Snapshot.Position), Is.LessThan(0.0001f));
            ProcessMouse(rig, new MouseState { position = pointer + Vector2.right * 30f }.WithButton(MouseButton.Left));
            Assert.Greater(reference.Snapshot.Position.x, initial.x);
            bus.SetCalibrationLocked(true);
            Vector3 lockedPosition = reference.Snapshot.Position;
            ProcessMouse(rig, new MouseState { position = pointer + Vector2.right * 60f }.WithButton(MouseButton.Left));
            Assert.IsFalse(rig.IsDraggingObject);
            Assert.AreEqual(lockedPosition, reference.Snapshot.Position);
            Assert.AreEqual(0, agentEvents);
            bus.SetCalibrationVisible(false);
            Assert.IsFalse(reference.GetComponent<Collider>().enabled);
        }

        [Test]
        public void XrDisplayDrop_DoesNotRestoreDesktopOverview()
        {
            var rig = CreateDesktopRig(new SimulationCommandBus(), out var camera);
            var platform = rig.gameObject.AddComponent<XRPlatformAdapter>();
            rig.Initialize(camera);
            rig.EnableDesktopOverview(Vector3.zero);
            var active = typeof(XRPlatformAdapter).GetProperty(nameof(XRPlatformAdapter.IsXRHeadsetActive));
            active.SetValue(platform, true);
            Invoke(rig, "UpdateDesktopView");
            Assert.IsFalse(camera.orthographic);
            var trackedPosition = new Vector3(0.4f, 1.6f, 0.8f);
            camera.transform.position = trackedPosition;
            active.SetValue(platform, false);
            Invoke(rig, "UpdateDesktopView");
            rig.CenterCamera();
            Assert.IsFalse(camera.orthographic);
            Assert.AreEqual(trackedPosition, camera.transform.position);
        }

        private DesktopInteractionRig CreateDesktopRig(SimulationCommandBus bus, out Camera camera)
        {
            camera = NewObject("Desktop Camera").AddComponent<Camera>();
            camera.stereoTargetEye = StereoTargetEyeMask.None;
            camera.pixelRect = new Rect(0, 0, 800, 600);
            var rig = NewObject("Desktop Rig").AddComponent<DesktopInteractionRig>();
            rig.Initialize(camera, bus);
            rig.IgnoredScreenGuiRect = Rect.zero;
            _mouse = InputSystem.AddDevice<Mouse>();
            return rig;
        }

        private AgentEntity CreateAgent(SimulationCommandBus bus, AgentShapeType shape, Vector3 position)
        {
            var agent = NewObject("Agent").AddComponent<AgentEntity>();
            agent.Configure(7, shape, AgentMovementMode.Teleport, 0.3f, bus);
            agent.transform.position = position;
            Physics.SyncTransforms();
            return agent;
        }

        private void ProcessMouse(DesktopInteractionRig rig, MouseState state, Keyboard keyboard = null)
        {
            InputSystem.QueueStateEvent(_mouse, state);
            InputSystem.Update();
            Invoke(rig, "HandleMouseAgentInteraction", _mouse, keyboard);
            Invoke(rig, "UpdateDragCue", _mouse.leftButton.isPressed);
        }

        private static Button FindWorldButton(Transform panel, string label)
        {
            foreach (var button in panel.GetComponentsInChildren<Button>(true))
                if (button.name == label) return button;
            Assert.Fail("World panel button missing: " + label);
            return null;
        }

        private static void Invoke(object target, string method, params object[] args)
        {
            target.GetType().GetMethod(method, BindingFlags.Instance | BindingFlags.NonPublic).Invoke(target, args);
        }
    }

    /// <summary>Route synthetic input to player state even when CLI tests run without Game view focus.</summary>
    internal sealed class SyntheticInputScope : System.IDisposable
    {
        private readonly InputSettings _previousSettings = InputSystem.settings;
        private readonly InputSettings _testSettings;
        private readonly HideFlags _previousHideFlags;

        public SyntheticInputScope()
        {
            // Clone so test-only focus behavior never changes the project's input settings asset.
            _previousHideFlags = _previousSettings.hideFlags;
            _testSettings = Object.Instantiate(_previousSettings);
            _testSettings.hideFlags = HideFlags.DontSave;
            _testSettings.backgroundBehavior = InputSettings.BackgroundBehavior.IgnoreFocus;
            _testSettings.editorInputBehaviorInPlayMode = InputSettings.EditorInputBehaviorInPlayMode.AllDeviceInputAlwaysGoesToGameView;
            // Input System destroys its default HideAndDontSave settings when replaced.
            // Retain that instance so teardown can restore it, including its original flags.
            if (_previousHideFlags == HideFlags.HideAndDontSave)
                _previousSettings.hideFlags = HideFlags.DontSave;
            InputSystem.settings = _testSettings;
            InputSystem.Update();
        }

        public void Dispose()
        {
            InputSystem.settings = _previousSettings;
            _previousSettings.hideFlags = _previousHideFlags;
            Object.DestroyImmediate(_testSettings);
        }
    }
}
