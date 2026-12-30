# SpatialMAS — Unity 6 Developer Guide (`DEVELOPER_GUIDE.md`)

## 1. Repository & Assembly Structure

SpatialMAS uses strict **Assembly Definitions (`.asmdef`)** under `Assets/_SpatialMAS/` for fast incremental compilation and clean test isolation:

- **`SpatialMAS.Runtime.asmdef`** (`Assets/_SpatialMAS/Runtime/`):
  - `Core/`: `SpatialMASBootstrapper`, `SimulationCommandBus`, `SpatialCoordinateMapper`, `SpatialMASConfig`, `SpatialCalibrationReference`
  - `Networking/`: `OscPacketCodec`, `OscUdpServer`, `OscUdpClient`, `OscProtocolRouter`
  - `Audio/`: `IAgentAudioSynth`, `NativeDspSynthesizer`, `SpatialAudioBankPlayer`, `AudioListenerProxy`
  - `Agents/`: `AgentManager`, `AgentEntity`, `AgentVisualController`, `ProceduralMeshFactory`
  - `Environment/`: `BoundaryManager`, `EnvironmentArrowManager`
  - `LocalComm/`: `LocalCommManager`
  - `XR/`: `XRPlatformAdapter`, `XRModeSwitcher`, `XRInteractionRigSetup`, `XRTrackedHandInteractor`, `XRHandSkeletonVisual`, `XRHandTrackingProcessor`, `XRHandPinchHysteresis`, `XRUserEmbodimentBridge`, `DesktopInteractionRig`
  - `Scenarios/`: `IScenarioModule`, `ScenarioManager`, and `BuiltIn/` scenarios (`0..5`)
  - `Logging/`: `DataRecordingService`, `EmbodimentTelemetrySampler`, `WifiLogExportServer`
  - `UI/`: `SpatialResearcherHUD`
- **`SpatialMAS.Editor.asmdef`** (`Assets/_SpatialMAS/Editor/`):
  - `SpatialMASEditorBuilder.cs`: Deterministic 1-click generator for all materials, prefabs, OpenXR settings, and `SpatialMAS_Main.unity`.
  - `MultiPlatformBuildProfileHelper.cs`: 1-click player builders for Meta Quest 3 (`Android`), Apple Vision Pro (`VisionOS`), Windows, macOS, and Linux.
- **`SpatialMAS.Tests.EditMode.asmdef`** & **`SpatialMAS.Tests.PlayMode.asmdef`** (`Assets/_SpatialMAS/Tests/`):
  - Automated NUnit test suites.

---

## 2. One-Click Project & Scene Generation

You never need to manually wire GameObjects in the Unity Inspector. After opening the project in **Unity 6 (`6000.6.8f1`)**:
1. In the top menu bar, click **`SpatialMAS > 1. Build Complete Project (Materials, Prefabs, OpenXR & Main Scene)`** (or **`SpatialMAS > Build Full SpatialMAS Scene & Prefabs`**).
2. This executes [`SpatialMASEditorBuilder.BuildAll()`](../Assets/_SpatialMAS/Editor/SpatialMASEditorBuilder.cs), which deterministically creates:
   - `Assets/_SpatialMAS/SpatialMASConfig.asset` & `Assets/_SpatialMAS/Resources/DefaultSpatialMASConfig.asset`
   - `Assets/_SpatialMAS/Materials/` (and `Assets/_SpatialMAS/Resources/`): `Mat_SpatialMAS_AgentInstanced.mat`, `Mat_SpatialMAS_BoundaryTranslucent.mat`, `Mat_SpatialMAS_Wavefront.mat`, `Mat_SpatialMAS_Arrow.mat`, `Mat_SpatialMAS_VRFloor.mat`, `Mat_SpatialMAS_VRGridLine.mat`
   - `Assets/_SpatialMAS/Prefabs/Agent_Sphere.prefab`, `Agent_Cube.prefab`, `Agent_Pyramid.prefab`
   - `Assets/_SpatialMAS/Scenes/SpatialMAS_Main.unity` (complete with `ARSession`, `XROrigin`, `TrackedPoseDriver`, `XRHandPinchHysteresis`, and `SpatialMASBootstrapper`).

You can also run this via the Unity CLI (`com.unity.pipeline`):
```powershell
unity command script run --file Assets/_SpatialMAS/Editor/SpatialMASEditorBuilder.cs --entry SpatialMAS.Editor.SpatialMASEditorBuilder.BuildAll
```

---

## 3. Building for Multiplatform Headsets (Quest 3, Apple Vision Pro, OpenXR & Desktop)

Use the **`SpatialMAS > Build Target`** menu in Unity Editor:
- **Meta Quest 3 / 3S / Pro & Android OpenXR**: `SpatialMAS > Build Target > Build Meta Quest & Android OpenXR (.apk)`
- **Apple Vision Pro (`visionOS`, experimental scaffolding)**: The build menu exists, but a visionOS XR provider, input integration, and device validation are still required.
- **Windows / macOS / Linux Standalone**: Select the corresponding desktop target under `SpatialMAS > Build Target`.

### How Multiplatform Differences Are Handled Automatically
- [Hand joint capture, OSC and replay](HAND_JOINTS.md) describes the optional XR Hands data path, OpenXR source and scale readers, session schema, and how to test Link and native Quest independently.
- [`XRPlatformAdapter.cs`](../Assets/_SpatialMAS/Runtime/XR/XRPlatformAdapter.cs) rechecks running displays, including delayed Link initialization, and enables tracked camera input only with an active headset. Desktop navigation yields to headset tracking. [`XRModeSwitcher.cs`](../Assets/_SpatialMAS/Runtime/XR/XRModeSwitcher.cs) independently checks Meta passthrough capability/provider availability before enabling AR managers and removing the preview grid. `DisplayStatus` distinguishes VR, MR starting, active MR, desktop preview, and unavailable MR; a requested MR mode alone does not mean passthrough is running.
- [`XRHandPinchHysteresis.cs`](../Assets/_SpatialMAS/Runtime/XR/XRHandPinchHysteresis.cs) uses the tracked hand’s `XRCommonHandGestures.TryGetAimPose` for panel pointing and distance grabs. If unavailable or invalid, it tries tracked Meta Aim with the Valid flag, then the interactor uses its physical hand or controller orientation. The far ray reads a fresh pose each frame and applies Camera Offset once. Pinch classification and system gesture suppression still use Meta Aim when available, with optical joint and controller input fallbacks. Physical hand telemetry uses joint/root poses independently of pointing.
- [`XRHandSkeletonVisual.cs`](../Assets/_SpatialMAS/Runtime/XR/XRHandSkeletonVisual.cs) retains its component name/GUID for scene compatibility, but now instantiates the Quest skinned hand meshes used by `helping_sources/laser-xr/Assets/Scenes/MR_HandsInteraction.unity`. The minimal asset closure is under `Assets/_SpatialMAS/Resources/Hands/`: `Models/LeftHand.fbx` and `RightHand.fbx`, the original reference materials plus the updated **SpatialMAS_HandOverlay** material, shaders, four shader subgraphs, and the highlight mask texture. Setup is programmatic; it does not import the complete demo rig or visual prefabs. The medium material preserves the reference settings, while the depth shader includes explicit URP stereo support. Asset provenance and license notices are in `Assets/_SpatialMAS/ThirdPartyNotices/`. `XRHandTrackingEvents` supplies Dynamic updates to `XRHandSkeletonDriver` and `XRHandMeshController`, including visibility changes on tracking acquisition/loss.
- Hand visuals share the same tracking-origin frame as interactions and recorded physical poses. The visual container stays at identity under that origin; its skeleton driver applies the tracked wrist/root pose. Do not also position its parent at the wrist/aim pose or add a manual calibration offset, which would apply tracking twice. Provider wrist/tip pose comparisons validate this coordinate path; visual overlap with real hands in passthrough remains an in-headset check.
- `AgentEntity` explicitly registers its trigger collider with `XRGrabInteractable`; XRI's automatic collider discovery excludes triggers. If adding a collider after an interactable is enabled, disable the interactable before updating its collider list and re-enable it afterward so the interaction manager refreshes its collider mapping. Keep agent colliders as triggers and the near/far casters configured to hit triggers. PlayMode regressions exercise near and far selection, movement, release, and pooled reuse through the interaction manager.
- The generated world panel uses `TrackedDeviceGraphicRaycaster`, `XRUIInputModule`, and tracked ray/button input. Its Text/Image graphics use `Resources/Mat_SpatialMAS_WorldUI.mat` with the `SpatialMAS/World UI Stereo` shader and explicit single-pass instanced stereo handling. Runtime setup repairs canvas camera/input references and pending interactor registrations. Initial placement waits for tracked head poses, then leaves the panel anchored in the world; **Move Panel Here** repositions it. Scenario, preset, pause/reset, MR/VR, recording, IDs, next physical layout/placement, and calibration reference controls are available, alongside the desktop IMGUI panel.

### Quest Link Configuration and Passthrough Diagnostics

The updated picking path uses a physical Palm/Wrist-oriented interaction anchor, index/middle pinch latches and guarded palm grasp, release-opening stabilization, and adaptive filtering on that anchor only. `XRHandTrackingProcessor` remains a compatibility component but no longer modifies subsystem joints. Telemetry continues to sample provider poses. Native Meta Aim drives UI independently. Agent grab smoothing/easing and attachment velocity scaling are disabled; far pickup resets the ray offset and summons immediately. Near misses between the contact threshold and 22 cm are rejected. Cube surface checks currently retain the existing sphere collider approximation. See [hand interaction validation](HAND_INTERACTION_VALIDATION.md) and the [isolated reference scene](../Assets/_SpatialMAS/InteractionLab/README.md) for testing and native build helpers.

`SpatialMASEditorBuilder` enables **Composition Layers Support** explicitly alongside Meta Session/Camera features for both Standalone and Android; enabling the camera feature alone is insufficient. Editor Play uses Standalone XR settings regardless of the selected build target. Camera/pipeline HDR are disabled, and MR disables camera post-processing while clearing to transparent black. Meta's `ARCameraManager` starts the compositor passthrough layer; `ARCameraBackground` is unnecessary. See [Unity's passthrough setup](https://docs.unity3d.com/Packages/com.unity.xr.meta-openxr@2.6/manual/features/camera/passthrough.html) and [graphics settings](https://docs.unity3d.com/Packages/com.unity.xr.meta-openxr@2.6/manual/get-started/graphics-settings.html).

Windows Link testing additionally requires the Meta OpenXR runtime and Link's developer passthrough/spatial-data options; restart the Editor after changing them. The headset receives compositor passthrough, while Game view can remain black behind virtual content. See [Unity's Link requirements](https://docs.unity3d.com/Packages/com.unity.xr.meta-openxr@2.6/manual/get-started/link.html) and the [setup guide's Link workflow](SETUP_AND_USAGE_GUIDE.md#411-quest-link-passthrough-in-the-windows-editor). Provider/status and generated-rig regressions are automated checks; visual passthrough, stereo UI, hand/controller interactions, and performance require a headset test.

---

## 4. Authoring a New Modular Scenario ("Logic Pack")

For a runtime visual add-on, see [Crowd Avoidance colour maps](SCENARIOS_AND_AUDIO.md#runtime-colour-maps) and the [OSC contract](OSC_API_SPECIFICATION.md#25-runtime-colour-map-packs). An installed app accepts new compatible maps without recompilation. The steps below add a new compiled behaviour and require a rebuilt app.

To add a new scenario (or commercial Logic Pack):
1. Create a class implementing [`IScenarioModule`](../Assets/_SpatialMAS/Runtime/Scenarios/IScenarioModule.cs):
   ```csharp
   using SpatialMAS.Core;
   using SpatialMAS.Scenarios;

   public class CustomFlockingLogicPack : IScenarioModule
   {
       public int ScenarioId => 6;
       public string DisplayName => "6. Custom Flocking Logic Pack";
       public string ShortDescription => "Custom behavioral experiment.";

       private ScenarioContext _ctx;

       public void OnScenarioStart(ScenarioContext context)
       {
           _ctx = context;
           _ctx.Bus.InstantiateAgents(AgentShapeType.Sphere, AgentMovementMode.Teleport, 20, 0.06f, "127.0.0.1", 6012);
       }

       public void OnScenarioTick(float deltaTime)
       {
           // Update agent positions, colors, and synth notes via _ctx.Bus
       }

       public void OnScenarioStop() => _ctx.Bus?.SetAgentMute(-1, true);
       public void SetParameter(string paramName, float value) { }
       public void ApplyPreset(int presetIndex) { }
   }
   ```
2. Register it in `ScenarioManager.Initialize()` via `RegisterScenario(new CustomFlockingLogicPack())`.

Scenarios store world-meter state and use `ScenarioContext.ScenarioCenter` plus `ScenarioContext.Layout` for the next spawn. Layouts contain literal physical dimensions and motion defaults. There is no global scale or frame-rebasing interface. Calibration reference changes must not affect simulation state. `ScenarioManager.ParameterApplied` and `PresetApplied` record direct UI/module changes as session events. See [the coordinate and recording contract](ARCHITECTURE.md#5-physical-coordinate-and-calibration-contract).

Calibration manipulation settings live on `SpatialCalibrationReference`. The selected mode configures the XR grab axes, and desktop rotation captures a ring plane and starting orientation at mouse down. The manipulation revision invalidates a desktop capture when the marker is locked, hidden, or switched to another mode. The pose setter remains the shared entry point for XR, desktop, and OSC, and publishes the existing calibration snapshot when the pose changes. Axis selection and manipulation mode are UI state.

---

## 5. Plugging in an Optional Custom Audio Engine (e.g., `CsoundUnity` or `FMOD`)

Every agent currently uses [`NativeDspSynthesizer.cs`](../Assets/_SpatialMAS/Runtime/Audio/NativeDspSynthesizer.cs). `IAgentAudioSynth` defines an adapter contract, but `AgentEntity` still holds a concrete native synth reference. A custom backend requires changing that binding and construction path; attaching another component alone does not replace it.

## 6. Regression Tests

Keep Unity NUnit regressions in the existing EditMode/PlayMode assemblies and run them locally through Unity CLI or Test Runner. Coverage includes recording restarts and synchronized world samples, calibration independence/locking/history, physical layout reset stability, canonical and legacy OSC units, continuous-tone ordering, XR settings and generated inputs/UI, listener ownership, desktop click/drag lifecycle, OSC targeting/movement/boundaries, explicit physical sizes/placement, and scenario controls/assembly graphs. Synthetic hand/mouse input tests temporarily clone the input settings to ignore window focus and restore the original settings afterward, allowing CLI runs with an unfocused Game view. Hardware interaction and platform performance remain device checks.

GitHub CI intentionally runs only asset/JSON integrity and Python packet/feedback tests. It installs `python-osc` and requires no Unity license, Unity Docker image, .NET SDK, NumPy, or device simulator. The live OSC verifier first requires a matching handshake and reports traffic transmission separately from runtime behavior; `--dry-run` sends no traffic.

### Scenario transition and cleanup commands

The researcher HUD holds a pending choice until confirmation. Confirmed switches use the command bus with source xr_panel, desktop_ui, or desktop_shortcut. The OSC router supplies osc and dispatches immediately. ScenarioManager resolves the destination before changing the world, stops the outgoing scenario, flushes agent synthesis, and removes agents, boundaries, handles, and arrows before starting the destination. Pooling and disabling removed objects releases selection. Reset reloads the active scenario using the pending layout and spawn center.

The HUD polls the threadsafe receive and send counters on the main thread and holds each corresponding activity light for 450 ms after a change. Traffic can include messages unrelated to the current simulation.

EmbodimentTelemetrySampler writes executed actions to the existing session_events.csv stream through the recorder. The scenario_switch and clear_all payloads contain source, fromScenario, toScenario, agentsRemoved, boundariesRemoved, and arrowsRemoved. A count of -1 means the relevant manager was unavailable. Clear All uses the active scenario for both IDs. The existing columns provide timestamp, elapsed time, frame, and session ID. scenario_state remains a snapshot of the active state.
