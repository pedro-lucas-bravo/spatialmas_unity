# Run a participant session

Use this guide to prepare an activity, collect participant data and check the files afterwards. With a Quest headset you can record the participant’s head and hand positions alongside the virtual objects. On desktop you can record how the participant moves objects and steers the virtual camera with a mouse and keyboard. For your first installation, [set up the app and export a test session](docs.html#first-session) before inviting a participant. To look up a field in an exported file, open the [Data Dictionary for Session Files](recording-data-dictionary.html).

<details class="participant-information">
<summary>App version and recording format</summary>
<p>This guide covers SpatialMAS version 0.1.0. Its data files use recording format version 2. When comparing sessions, check the <code>schemaVersion</code> field in each session’s metadata file and keep the app version with your study notes.</p>
</details>

:::: {.device-guides}

::: {#guide-quest .device-panel}

## Run a session on Quest {#quest}

### Prepare the headset and the activity {#set-up-the-scene}

1. **Check your equipment.** Open the supplied app on the Meta Quest 3 with hand tracking enabled. With your hands free, check that the headset shows your hands and that you can point and pinch. Have a computer with a browser on the same trusted network for downloading the recording. If you plan to hide the controls with **Participant Mode**, have the paired **left Touch controller** within the researcher’s reach.
2. **Open the Researcher Panel.** Touch the launcher on the back of your left hand with your right index finger for about one second. Point and pinch to select a control. If the panel is in the participant’s way, pinch and hold its title to reposition it. Choose **Pin in room** or **Follow user** to control where it appears.

    <details class="session-controls">
    <summary>How do I enter and exit Participant Mode?</summary>

    **Enter.** At the bottom of the **Researcher Panel**, point at **Participant Mode** and pinch, or aim a **Touch controller** at the button and press the trigger. The panel and its hand launcher disappear. The scene and any active recording continue.

    **Exit.** On a standalone Quest, hold **X** and **Y** together on the paired **left Touch controller** for about two seconds, then release both. The **Researcher Panel** reappears.

    **Using an external controller?** In the current app, entering and exiting **Participant Mode** requires local input. While the panel is hidden, a connected OSC program can still control the trial and send `/recorder/start` or `/recorder/stop` (no arguments). See the [OSC connection guide](connect.html#connection) and [OSC API reference](osc-api.html).

    </details>

3. **Prepare the trial conditions.** For a [built-in scenario](examples.html#scenes), open **Researcher Panel → Setup**. Choose **Next: Compact** for smaller objects in a smaller play area, or **Next: Room Layout** for larger objects spread over more space. Open **Run**, choose the scenario and confirm. The layout applies when the scenario loads or resets and can also change its starting speed. Select the preset for your study and check the starting position, space and sound.

    For a trial designed in your own software, follow the [external controller connection guide](connect.html#connection). A controller can change a built-in scenario or create its own scene. For a controller that creates the objects, choose **Run → 0 · External OSC**. [Sound Orbits](python-controller.html#run) shows how to run a complete trial from a computer.
4. **Check the data you need.** Make a [short test recording](docs.html#quest). Inspect its files to check that the app captured the head, hand or virtual object movements your study needs. If your study compares positions with a physical instrument, [set up a common spatial reference](#align-with-a-physical-reference-if-your-study-uses-one).

### Record the participant session and export the data {#record-the-task}

1. **Start a fresh recording.** In **Researcher Panel → Session**, stop any test recording, then select **Start recording**. Check that the panel reports that recording is active.
2. **Help the participant put on the headset.** Give the participant the task instructions. If you want to hide the researcher controls, select **Participant Mode** before passing them the headset. The scene and data collection continue while the panel and hand launcher are hidden. Help the participant put on and adjust the headset, then check that they can see the scene before asking them to begin.
3. **Finish the session.** If you used **Participant Mode**, hold **X and Y together on the paired left Touch controller** for about two seconds, then release both. Open **Session** and select **Stop recording**. The panel shows the last session ID.
4. **Download the data.** Keep the app open and the headset awake. On the computer, enter the full **Log download address** shown under **Researcher Panel → Session** in the browser’s address bar, including the number after the colon. It may look like `http://192.168.1.42:8080/`. Use the address shown in your app. Select **Download session ZIP** beside the session’s start time (UTC). [Check the files](#keep-the-complete-recording) before starting the next participant.

:::

::: {#guide-desktop .device-panel}

## Run a session on desktop {#desktop}

### Prepare the computer and the activity {#desktop-controls}

1. **Open the supplied desktop app.** Have a keyboard, mouse, and speakers or headphones ready if sound is part of the task. The same computer can run the scene and download the recording. Press **H** to show the **Researcher Control Panel** if it is hidden.
2. **Prepare the trial conditions.** For a [built-in scenario](examples.html#scenes), choose **Next: Compact** for smaller objects in a smaller area or **Next: Room Layout** for larger objects in a larger area. Press the scenario’s number key (**1–5**) and confirm if prompted. Layout and placement apply on the next load or reset. Select the preset and initial view for your trial.

    To run a trial from your own software, follow the [external controller connection guide](connect.html#connection). Keep the appropriate built-in scenario active if your program controls it. To start with an empty scene, press **0** for **External OSC**, as in [Sound Orbits](python-controller.html#run).
3. **Check the participant’s controls.** Left-drag a movable object. Right-drag to orbit in the default orthographic view, middle-drag to pan and scroll to zoom. For a first-person task, select **Perspective** and check the starting viewpoint. Use **C** to recenter. In **Camera plane** drag mode, scroll while holding an object to change its depth.
4. **Check the data you need.** Make a [short test recording](docs.html#desktop) while moving an object and changing the view. Check the object’s path in `object_state.csv`. In `xr_embodiment.csv`, use `HeadPos*` and `HeadRot*` for the virtual camera’s position and orientation. In a mouse-and-keyboard session, `HeadSource` is `DesktopCamera` and `HeadTracked` is 0. The camera pose is still usable for viewpoint analysis. Both hand tracking flags are 0. Ignore the hand pose and pinch fields for those rows, even when the pose columns contain numbers. Follow mouse-driven object movements in `object_state.csv`.

### Record the participant session and export the data {#desktop-recording}

1. **Start a fresh recording.** If the panel shows **Stop CSV [L]**, click it to finish the previous recording. Click **Start CSV [L]** and check that the button changes to **Stop CSV [L]**. Each start creates a new session.
2. **Set the participant up at the computer.** Seat the participant at the computer with the mouse and keyboard and give them the task instructions. Press **H** if you want to hide the researcher controls. The recorder continues to collect data while the panel is hidden. Check that the participant can see the scene before asking them to begin.
3. **Finish the session.** Press **H** to restore the panel if needed, then click **Stop CSV [L]**. Leave the app open.
4. **Download the data.** On the same computer, enter the full address beside **Wi-Fi CSV Logs** in your browser’s address bar. It may look like `http://192.168.1.42:8080/`. Use the address shown in your app. Select **Download session ZIP** beside the session’s start time (UTC). [Check the files](#keep-the-complete-recording) before the next participant.

:::

::::

## Check your session files {#keep-the-complete-recording}

The ZIP contains measurements and event logs. If your protocol needs video or a recording of the sound heard by the participant, capture that separately. Extract the ZIP and keep all six files together. In `session_metadata.json` inside the ZIP, look for `sessionId` (the recording identifier) and `startedUtc` (the start time in UTC). Open a CSV file in a spreadsheet and check for data rows below the headings. Analyse the data according to your needs. For example, if the participant moved a cube, follow its `Id` in `object_state.csv` across successive samples.

The following files are included in the ZIP. See [Data Dictionary for Session Files](#recording-data-dictionary) for what each file contains.

| File | What it tells you |
|------|-------------------|
| `session_metadata.json` | The session identifier, recording format, starting configuration and how to interpret coordinates. |
| `xr_embodiment.csv` | Quest records the participant’s head and tracked hand positions and orientations. Desktop records the virtual camera’s position and orientation. Both include timing, tracking flags and scene information. |
| `object_state.csv` | Which objects were present and their recorded positions, orientations and dimensions at each sample. |
| `session_events.csv` | When the app logged changes such as a scene switch, preset change or tracking-origin update. |
| `calibration.csv` | The starting spatial reference and its revisions during the session. |
| `osc_traffic.csv` | The incoming and outgoing Open Sound Control messages logged during recording. |

If the download page doesn’t open, enter the address displayed by the running app and check that the computer can reach it. Some Wi-Fi networks block communication between devices. If the ZIP button is missing, stop recording and refresh the page.

## Data Dictionary for Session Files {#recording-data-dictionary}

Open a filename to see its fields. In the PDF, all six descriptions are expanded. Fields grouped on one row are separate columns or keys in the export.

<!-- recording-fields-start -->

<details class="recording-fields">
<summary>session_metadata.json · Recording settings and conventions</summary>

The JSON file describes one session. JSON groups related values inside named objects. For example, open `initialCalibration`, then `positionMeters`, then `y` to read the initial reference height in world metres.

| Field | What it records |
|:---|:---|
| `schemaVersion` | Number identifying the recording format. This dictionary covers version 2. |
| `sessionId` | Unique recording identifier, identical to `SessionId` in the CSV files. |
| `startedUtc` | UTC time when recording began, used to name the session folder. The elapsed-time clock starts after the files are created. |
| `sessionTag` | Optional label, when supplied. Up to 64 characters are saved, with unsupported characters replaced by underscores. |
| `coordinateFrame` | Name of the reference frame for saved poses, `UnityWorld`. |
| `positionUnits`, `velocityUnits` | Metres for position and metres per second for velocity. To estimate speed, divide distance travelled by elapsed time in seconds. |
| `axes`, `handedness` | X is right, Y is up and Z is forward in a left-handed coordinate system. |
| `quaternionOrder` | Rotation components in `xyzw` order. Read the four numbers together as one orientation. |
| `timeUnits` | Time conventions for the elapsed-millisecond and UTC columns. |
| `sampling` | Describes frame-limited sampling. Use elapsed times and sample identifiers when comparing observations. |
| `objectDimensions` | Convention used to express full sizes in metres along object-local axes. |
| `calibrationSemantics` | Describes the calibration marker as a reference pose. Moving it leaves recorded world poses in their original frame. |
| `legacyOsc`, `worldOsc` | Wire conventions for external messages. Legacy physical positions are in millimetres, X right, Y forward, Z up. Position commands under `/world` use millimetres and Unity X, Y, Z axes. |
| `initialCalibration` | Reference state at recording start, with the fields listed below. |
| `configuration` | App configuration snapshot at recording start, or `null` if unavailable. Settings can vary by build. Sample rows and events describe actual conditions during the trial. |
| `files` | List of filenames in the session, including this metadata file. |

**Fields inside `initialCalibration`**

| Field | What it records |
|:---|:---|
| `calibrationId` | Calibration reference identifier. The fallback value is `none`. |
| `revision` | Version number of the reference at recording start. |
| `positionMeters` | Reference origin with components `x`, `y`, `z` in world metres. |
| `rotationXyzw` | Reference orientation with quaternion components `x`, `y`, `z`, `w`. |
| `visible`, `locked` | Boolean settings. `visible` means the marker is shown and `locked` means its pose is protected from editing. |

**Fields inside `configuration`**

| Field | What it records |
|:---|:---|
| `oscListenPort` | Local UDP port for incoming OSC messages. |
| `defaultRemoteIp`, `defaultRemotePort` | Default destination IP address and UDP port for outgoing OSC messages. The active destination can be reconfigured by the controller. |
| `udpReceiveBufferSize` | Requested OSC socket receive buffer size, in bytes. |
| `httpLogServerPort` | TCP port for the app’s recording download page. |
| `autoStartRecording` | Whether recording is configured to start when the app launches. |
| `telemetrySampleRateHz` | Requested samples per second for body and object rows. The usual target is 50 Hz. The app captures at most one sample per rendered frame. |
| `scenarioCenter` | Default scene placement centre with `x`, `y`, `z` in world metres. |
| `scenarioLayout` | Default layout: 0 for Compact, 1 for RoomScale. |
| `calibrationPosition`, `calibrationRotation` | Configured initial reference pose. Position has `x`, `y`, `z` in metres. Rotation has quaternion components `x`, `y`, `z`, `w`. For the actual reference pose at recording start see `initialCalibration`. |
| `calibrationVisible`, `calibrationLocked` | Configured initial visibility and edit lock for the reference marker. |
| `defaultXRMode` | Default display mode: 0 for mixed-reality passthrough, 1 for immersive VR. |
| `targetRefreshRate` | Requested display refresh rate in hertz. Use the sample times to determine the recording rate achieved. |
| `lockAudioListenerToHead` | Whether the virtual audio listener is configured to follow the headset or camera. |
| `streamUserPoseOverOsc` | Whether the configuration enables outgoing OSC user-pose messages. |
| `enableUserRepellerField` | Configured starting state of the simulated user repulsion field. |
| `userRepellerRadiusMeters`, `userRepellerForce` | Configured base radius in metres and strength multiplier for user repulsion. See the embodiment rows for the active values. |
| `startupScenarioIndex` | Requested startup scene. In the standard prototype 0 is External OSC, 1 [Crowd Avoidance](crowd-avoidance.html), 2 [Swarmalators](swarmalators.html), 3 Attractors & Repellers, 4 [Musical Encounters](musical-encounters.html), and 5 Self-Assembly. |
| `researcherPanelRadius` | Default horizontal distance of the researcher panel from the user, in metres. |
| `researcherPanelMinDistance`, `researcherPanelMaxDistance` | Smallest and largest horizontal distance when dragging the panel, in metres. |
| `researcherPanelDepthDragDeadZone` | Hand travel towards or away from the user in metres before dragging changes panel depth. |
| `researcherPanelMoveMarkerSize`, `researcherPanelMoveMarkerStroke` | Size and stroke width of the panel’s move indicator, in metres. |
| `researcherPanelAngularDeadZone` | Yaw change in degrees before the panel responds to a turn. |
| `researcherPanelCatchUpSeconds` | Time constant for the panel’s angular adjustment, in seconds. |
| `researcherPanelHorizontalDeadZone`, `researcherPanelHorizontalStopDistance` | Horizontal displacement thresholds in metres for starting and settling the follow movement. |
| `researcherPanelHorizontalCatchUpSeconds` | Time constant for horizontal following, in seconds. |
| `researcherPanelVerticalDeadZone`, `researcherPanelVerticalStopDistance` | Vertical displacement thresholds in metres for starting and settling the height adjustment. |
| `researcherPanelVerticalCatchUpSeconds` | Time constant for vertical following, in seconds. |
| `researcherPanelPalette` | Panel colours. Each named entry below contains red (`r`), green (`g`), blue (`b`) and opacity (`a`) components, normally in the range 0 to 1. |

**Fields inside `configuration.researcherPanelPalette`**

| Field | What it records |
|:---|:---|
| `shell`, `inset`, `inactiveTab`, `button` | Outer panel, content surface and active tab, inactive tabs, and default buttons, respectively. |
| `buttonHoverTint`, `buttonPressedTint`, `buttonSelectedTint`, `buttonDisabledTint` | Button tints for hover, press, selection and disabled states. |
| `primaryText`, `secondaryText`, `accent` | Main text, supporting text and accent colour. |
| `tabMarker`, `selectionMarker`, `moveMarker` | Active tab, selection and panel-movement indicators. |
| `running`, `paused`, `pending` | Indicators for running, paused and pending states. |
| `recording`, `notRecording`, `confirmation` | Indicators for active recording, inactive recording and prompts requiring confirmation. |
| `hoverOutline`, `dragOutline`, `panelRay` | Outlines for hover and dragging, and the pointing ray over the panel. |
| `enabledEndpoint`, `disabledEndpoint` | Ray endpoint colours over enabled and disabled controls. |

</details>

<details class="recording-fields">
<summary>xr_embodiment.csv · Head, hands and session state</summary>

One row per captured sample, after the scene has updated. A pose gives an origin’s position and orientation. A tracked hand pose describes one point and orientation for that hand. Individual finger joint positions are outside this file’s schema. Positions use metres along world X (right), Y (up) and Z (forward). Orientation is a quaternion. Read its four components in X, Y, Z, W order. CSV flags use 1 for true and 0 for false.

**Quest and desktop recordings**

| Data | Quest | Desktop with mouse and keyboard |
|:---|:---|:---|
| Viewpoint | The app camera follows the headset. For physical head measurements, use samples with `HeadSource = XRTracked` and `HeadTracked = 1`. | `HeadPos*` and `HeadRot*` describe the virtual camera. `HeadSource = DesktopCamera` and `HeadTracked = 0` are expected. |
| Hands and pinch input | Use the tracking flag for each hand. A tracked pose may come from a hand root or a tracked device on that side. Record which input method the participant used. | `LHandTracked` and `RHandTracked` are 0. Hand positions can contain camera-relative placeholders that move with the camera. Skip the position, orientation and pinch fields for untracked hands. |
| Tracking frame | The headset can log tracking-origin updates. Use `TrackingRevision` and the `tracking_frame` event to interpret changes in the tracking frame. | Tracking-frame fields describe the app’s coordinate setup. They do not indicate physical head or hand tracking. |

**On both devices**, `xr_embodiment.csv` gives the time, scene and layout at each sample. Use `object_state.csv` for virtual object positions, orientations and dimensions. Match the two files on `SessionId` and `SampleId`. Both devices use the same export formats for session events, calibration and OSC traffic.

| Field | What it records |
|:---|:---|
| `TimestampISO` | UTC date and time when the app logged the row, from the recording device’s clock. |
| `ElapsedMs` | Milliseconds since this recording began, from a monotonic timer. Use differences between these values to measure intervals within the session. |
| `SessionId` | Unique recording identifier. Match this value across files from the same session. |
| `SampleId` | Sequential observation number starting at 1 in each recording. Pair this with `SessionId` to match a body row to all its object rows. |
| `Frame` | Unity frame number when the sample was taken. Frame numbers can skip between samples. |
| `Scenario` | Name of the active scenario. |
| `Layout` | Active placement layout, usually `Compact` or `RoomScale`. |
| `XRMode` | Display mode, normally `MRPassthrough` (mixed reality) or `VRImmersive`. Desktop can preview a mode. Use `HeadSource` to identify how the viewpoint was captured. |
| `ActiveAgents` | Number of active agents at this sample. Boundaries and arrows are counted separately from agents. |
| `FrameTimeMs` | Unscaled duration of the current Unity frame in milliseconds. For the time between recorded samples, subtract their `ElapsedMs` values. |
| `CoordinatesValid` | 1 when the app’s tracking origin and camera have unit scale within tolerance. Use for physical distances and check the relevant body tracking flags separately. |
| `CalibrationId` | Identifier of the calibration reference in use. Match with the calibration file. The fallback identifier is `none` if a reference is unavailable. |
| `CalibrationRevision` | Revision of the calibration reference at this sample. Match the same session, calibration identifier and revision in `calibration.csv`. |
| `TrackingRevision` | Version of the tracking frame at this sample. Look up its `tracking_frame` event when comparing measurements across tracking changes. |
| `ScenarioCenterX_m`, `ScenarioCenterY_m`, `ScenarioCenterZ_m` | World position of the active scenario centre, in metres. Use this to locate the scene within the world. |
| `HeadTracked` | 1 if the XR headset reports valid head tracking for this sample. Desktop camera rows have 0. |
| `HeadSource` | Source of the viewpoint: `XRTracked`, `XRUntracked` or `DesktopCamera`. Only the first identifies a tracked headset observation. |
| `HeadPosX_m`, `HeadPosY_m`, `HeadPosZ_m` | World position of the app viewpoint, in metres. On Quest this follows the headset. On desktop it follows the virtual camera. |
| `HeadRotX`, `HeadRotY`, `HeadRotZ`, `HeadRotW` | World orientation of the same viewpoint. |
| `LHandTracked`, `RHandTracked` | Per-side tracking flag. A tracked XR hand supplies its root pose when available. A fallback may use a tracked device on that side. The file has no separate column identifying that fallback. For a hand-tracking study, record the input method used. |
| `LHandPosX_m`, `LHandPosY_m`, `LHandPosZ_m` | Left hand’s reported world position in metres. Use samples with `LHandTracked = 1`. With tracking unavailable, including on desktop, a placeholder may still be present. |
| `LHandRotX`, `LHandRotY`, `LHandRotZ`, `LHandRotW` | Left hand’s reported world orientation. Use the left tracking flag to exclude unavailable poses. |
| `LPinch` | 1 when the app reports an active pinch or grab input for the tracked left side. This is a binary interaction state. |
| `RHandPosX_m`, `RHandPosY_m`, `RHandPosZ_m` | Right hand’s reported world position in metres. Use samples with `RHandTracked = 1`. With tracking unavailable, including on desktop, a placeholder may still be present. |
| `RHandRotX`, `RHandRotY`, `RHandRotZ`, `RHandRotW` | Right hand’s reported world orientation. Use the right tracking flag to exclude unavailable poses. |
| `RPinch` | 1 when the app reports an active pinch or grab input for the tracked right side. |
| `TrackingOriginPosX_m`, `TrackingOriginPosY_m`, `TrackingOriginPosZ_m` | World position of the tracking origin that places tracked poses in the scene, in metres. |
| `TrackingOriginRotX`, `TrackingOriginRotY`, `TrackingOriginRotZ`, `TrackingOriginRotW` | World orientation of the tracking origin. |
| `TrackingOriginScaleX`, `TrackingOriginScaleY`, `TrackingOriginScaleZ` | Scale factors of the tracking origin along the three axes. Unit scale is 1 on each axis. |
| `UserRepellerEnabled` | 1 when the simulated repulsion field around the user is enabled. |
| `UserRepellerRadius_m` | Configured radius of the base user repulsion field in metres. Individual scenario interactions may use a scaled radius. |
| `UserRepellerStrength` | Simulation multiplier controlling repulsion strength. Its value sets how strongly the simulation responds to nearby objects. |

</details>

<details class="recording-fields">
<summary>object_state.csv · Virtual objects</summary>

One row for each active agent, boundary or active arrow included in a sample. Use the session and sample identifiers to match it to the corresponding body row. When following an object, also track its kind, identifier and any scene resets or switches.

| Field | What it records |
|:---|:---|
| `TimestampISO` | UTC date and time when the app logged the row, from the recording device’s clock. |
| `ElapsedMs` | Milliseconds since this recording began, from a monotonic timer. Use differences between these values to measure intervals within the session. |
| `SessionId` | Unique recording identifier. Match this value across files from the same session. |
| `SampleId` | Sequential observation number starting at 1 in each recording. Pair this with `SessionId` to match a body row to all its object rows. |
| `Frame` | Unity frame number when the sample was taken. Frame numbers can skip between samples. |
| `Kind` | Object category: `Agent`, `Boundary` or `Arrow`. |
| `Id` | Integer identifier within the object category. An identifier can be reused after objects are removed or scenes change. |
| `Shape` | Shape label, for example `Sphere`, `Cube`, `Pyramid`, `Custom` or `Arrow`. |
| `PositionX_m`, `PositionY_m`, `PositionZ_m` | World position of the agent or arrow’s transform origin, or the boundary centre, in metres. |
| `RotationX`, `RotationY`, `RotationZ`, `RotationW` | World orientation as a quaternion, ordered X, Y, Z, W. |
| `DimensionsX_m`, `DimensionsY_m`, `DimensionsZ_m` | Full sizes along the object’s local axes, in metres. Agents and arrows use mesh bounds multiplied by world scale, or scale alone when the root has no mesh. Box boundaries use full side lengths and spherical boundaries use diameter on all three axes. |
| `MovementMode` | Agent movement setting, such as `Teleport`, `DirectVelocity` (also named `Follow`) or `Velocity`. Empty for a boundary or arrow. |
| `Grabbed` | 1 if the agent reports being held by the user. Boundaries and arrows write 0 here. |
| `Interactable` | 1 if the agent is enabled for user interaction. Boundaries and arrows write 0 in this column even when a separate scene control can move them. |
| `CoordinatesValid` | 1 when the app’s tracking origin and camera have unit scale within tolerance. Use for physical distances and check the relevant body tracking flags separately. |
| `CalibrationId` | Identifier of the calibration reference in use. Match with the calibration file. The fallback identifier is `none` if a reference is unavailable. |
| `CalibrationRevision` | Revision of the calibration reference at this sample. Match the same session, calibration identifier and revision in `calibration.csv`. |
| `TrackingRevision` | Version of the tracking frame at this sample. Look up its `tracking_frame` event when comparing measurements across tracking changes. |

</details>

<details class="recording-fields">
<summary>session_events.csv · Changes during recording</summary>

One row per logged event. Use the elapsed time and payload to identify periods with the same layout, tracking frame or scenario settings.

| Field | What it records |
|:---|:---|
| `TimestampISO` | UTC date and time when the app logged the row, from the recording device’s clock. |
| `ElapsedMs` | Milliseconds since this recording began, from a monotonic timer. Use differences between these values to measure intervals within the session. |
| `SessionId` | Unique recording identifier. Match this value across files from the same session. |
| `Frame` | Unity frame number associated with the event. −1 means the recorder did not attach a frame number. |
| `EventType` | Event label used to interpret the JSON details below. |
| `PayloadJson` | JSON object with event-specific values. Read the CSV cell first, then parse the JSON. Vectors contain `x`, `y`, `z`. Quaternions also contain `w`. |

**Event types and payloads**

| Event type | What it records |
|:---|:---|
| `RecordingStarted`, `RecordingStopped` | Recording lifecycle markers. Payload is an empty JSON object. |
| `CalibrationChanged` | `calibrationId`, `revision`, `positionMeters`, `rotationXyzw`, `visible` and `locked` describe the new reference state, using the same definitions as `initialCalibration` below. |
| `tracking_frame` | `revision` identifies the new tracking frame. `position_m` is its world position, `rotation_xyzw` its world orientation and `scale` its per-axis scale. `coordinatesValid` reports the unit-scale check. `reason` is `initial`, `tracking_origin_updated` or `rig_transform_changed`. |
| `scenario_state` | `scenarioId` and `scenarioName` identify the active scenario. `activeLayout` and `activeCenter_m` describe its current layout and centre. `nextLayout` and `nextCenter_m` are the settings for the next load. `paused` records whether simulation is paused. Centres have world x, y, z in metres. |
| `scenario_parameter` | `name` identifies the scenario parameter and `value` gives the number supplied. Its unit and meaning depend on the parameter and scene. |
| `scenario_preset` | `presetIndex` identifies the selected preset for this scenario. |
| `scenario_switch`, `clear_all` | `source` identifies the requester. `fromScenario` and `toScenario` are the previous and destination scenario IDs. `agentsRemoved`, `boundariesRemoved` and `arrowsRemoved` report category counts before clearing the world (−1 if unavailable). |

</details>

<details class="recording-fields">
<summary>calibration.csv · Reference history</summary>

The first row captures the reference at recording start. Further rows record changes to its pose, visibility or lock state. The marker provides a reference for later comparison. The recorded head, hand and object poses stay in world coordinates.

| Field | What it records |
|:---|:---|
| `TimestampISO` | UTC date and time when the app logged the row, from the recording device’s clock. |
| `ElapsedMs` | Milliseconds since this recording began, from a monotonic timer. Use differences between these values to measure intervals within the session. |
| `SessionId` | Unique recording identifier. Match this value across files from the same session. |
| `CalibrationId` | Identifier for this calibration marker. The same marker can span several recordings. Use the session identifier as well when joining. |
| `Revision` | Version of the marker state. Match this integer to `CalibrationRevision` in the sample files. Visibility or locking alone can advance it. |
| `PositionX_m`, `PositionY_m`, `PositionZ_m` | World position of the marker origin, in metres. |
| `RotationX`, `RotationY`, `RotationZ`, `RotationW` | World orientation of the marker as a quaternion, in X, Y, Z, W order. |
| `Visible` | 1 when the calibration marker is shown in the scene. |
| `Locked` | 1 when pose editing of the marker is locked. |

</details>

<details class="recording-fields">
<summary>osc_traffic.csv · External messages</summary>

Each row is an [Open Sound Control (OSC)](what-is-osc.html) message logged by SpatialMAS. Look up the address in the [OSC API reference](osc-api.html) to interpret the arguments. Timing describes when the app logged a message. Measuring network latency, instrument output or audible onset requires additional observations.

| Field | What it records |
|:---|:---|
| `TimestampISO` | UTC date and time when the app logged the row, from the recording device’s clock. |
| `ElapsedMs` | Milliseconds since this recording began, from a monotonic timer. Use differences between these values to measure intervals within the session. |
| `SessionId` | Unique recording identifier. Match this value across files from the same session. |
| `Direction` | `IN` for a message received by SpatialMAS, `OUT` for an outgoing message logged by its OSC router. |
| `OscAddress` | OSC address of the logged message, such as `/connect` for the incoming request or `/test/alive/` for the outgoing reply. |
| `Arguments` | Ordered argument values rendered as text in a single CSV field. Values are comma-separated and can be empty. Numbers may be rounded for text output. Use a CSV reader to preserve quoted fields. |

</details>

<!-- recording-fields-end -->

## Use the recorded data

Start with a question about the activity. For example, you could compare the virtual paths of two objects, measure how long a participant held the viewpoint in one direction, or compare tracked hand movement before and after a scene change. Choose the rows and fields that represent the measurement on the device you used.

- **Match samples.** Join the embodiment and object tables using both `SessionId` and `SampleId`. One embodiment sample can have many object rows. Follow an individual object using its type and ID within the relevant scene and trial.
- **Measure elapsed time.** Use `ElapsedMs` to calculate durations. The default target is 50 samples per second, with at most one observation per rendered frame. Actual intervals can vary.
- **Check tracking quality.** For physical head or hand movement, keep samples with valid coordinates and the relevant tracking flag set to 1. Inspect gaps before computing distances or speeds. Use the camera pose for desktop viewpoint analyses.
- **Identify trial conditions.** Scene switches and preset changes can occur within a recording. Compare the events and scene context with your study notes to select the intended intervals. To record another trial separately, stop the current recording and start a new one.

For a worked example, the [browser analysis workbook](handbook.html#workbench) compares a tracked right hand with the nearest moving object in two [Crowd Avoidance](crowd-avoidance.html) recordings. You can also choose the embodiment and object CSVs from one of your own headset sessions. The browser processes the files on your computer. In the [offline researcher kit](downloads.html#researcher-kit), open **analysis/index.html**.

### Align with a physical reference if your study uses one

When you compare SpatialMAS data with another tracking system, choose a point and orientation that both systems can observe. On Quest, open **Researcher Panel → Setup → Calibration reference**. On desktop, press **H** if the **Researcher Control Panel** is hidden, then find **Calibration reference** below the layout controls. Select **Unlock**, move and rotate the marker to align it with your reference, check **Pose details**, then select **Lock**. You can hide the marker afterwards. The recorded positions use world coordinates. Match each sample’s calibration revision to the reference pose in the calibration file when transforming data into another coordinate frame.

Check alignment again after the headset wakes or the tracking origin changes. The newer reference controls still need feedback from headset sessions. For timing comparisons with external sensors or measured sound onset, establish a shared timing reference for those instruments separately.

## Scenes in the installed app

Use the scene and preset names shown in your delivered build. These examples illustrate activities you can select for a session.

- **1 · [Crowd Avoidance](crowd-avoidance.html).** Move among virtual pyramids and observe changes in their motion and sound.
- **2 · [Swarmalators](swarmalators.html).** Move a coloured cube and listen as the rhythms of neighbouring objects change.
- **3 · Attractors.** Move a cyan attractor or a red repeller to change the paths of nearby objects.
- **4 · [Musical Encounters](musical-encounters.html).** Bring two red cubes close together to sustain a note. Move the green diamond to reposition the arena and its moving spheres.
- **5 · Self-Assembly.** Grab cubes and dock them face to face to build a structure.
- **0 · External OSC.** Choose this empty scene for an external controller that creates objects, such as [Sound Orbits](python-controller.html).

### Use an optional controller

To control a scene with another program, see [What is OSC?](what-is-osc.html) and the [connection guide](connect.html). Run the controller on your computer. If it changes an existing scene, open that scene first. If it creates the scene, choose **External OSC**. The [Sound Orbits example](python-controller.html) includes the Python source, commands and expected feedback.
