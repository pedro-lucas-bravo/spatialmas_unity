# Run a participant session

Choose the device running SpatialMAS. Before inviting a participant, [make and export a test recording](docs.html).

The steps below use the controls in SpatialMAS. To manage a trial from a computer while the participant wears the headset, you can use [SpatialMAS Companion](#control-the-researcher-panel-from-a-computer).

<details class="participant-information">
<summary>App version and recording format</summary>
<p>This guide covers SpatialMAS version 0.1.0. Its data files use recording format version 2. When comparing sessions, check the <code>schemaVersion</code> field in each session’s metadata file and keep the app version with your study notes.</p>
</details>

:::: {.device-guides}

::: {#guide-quest .device-panel}

## Run a session on Quest {#quest}

### Prepare the headset and the activity {#set-up-the-scene}

1. **Check your equipment.** Open SpatialMAS on the Meta Quest 3 with hand tracking enabled. Check that you can see your hands and point and pinch. Have a computer with a browser on the same trusted network for downloading the recording. Keep the paired **left Touch controller** within reach if you plan to use **Participant Mode**. If you have Companion, [check the connection](companion.html#connect) before the trial.
2. **Open the Researcher Panel.** Touch the launcher on the back of your left hand with your right index finger for about one second. Point and pinch to select a control. If the panel is in the participant’s way, pinch and hold its title to reposition it. Choose **Pin in room** or **Follow user** to control where it appears.

    <details class="session-controls">
    <summary>How do I enter and exit Participant Mode?</summary>

    **Enter.** At the bottom of the **Researcher Panel**, point at **Participant Mode** and pinch, or aim a **Touch controller** at the button and press the trigger. The panel, hand launcher, researcher skeleton and joint status disappear. The scene, any active recording and live OSC output continue.

    **Exit.** On a standalone Quest, hold **X** and **Y** together on the paired **left Touch controller** for about two seconds, then release both. The **Researcher Panel** reappears.

    **From the computer.** With a compatible version of SpatialMAS, turn **Participant mode** on or off in [Companion](companion.html#participant-mode). Wait for confirmation. If the connection fails, use the left Touch controller to restore the panel.

    </details>

3. **Prepare the trial conditions.** For a [built-in scenario](examples.html#scenes), open **Researcher Panel → Setup**. Choose **Next: Compact** for smaller objects in a smaller play area, or **Next: Room Layout** for larger objects spread over more space. Open **Run**, choose the scenario and confirm. The layout applies when the scenario loads or resets and can also change its starting speed. Select the preset for your study and check the starting position, space and sound.

    You can also [prepare a scene in Companion](companion.html#run). For a trial designed in your own software, [choose how to connect your controller](external-controllers.html#develop). It can change a built-in scenario or create its own scene. For a controller that creates objects, choose **Run → 0 · External OSC**, as in [Sound Orbits](python-controller.html#run).
4. **Check the data you need.** For individual finger movements, [enable hand joint recording](#hand-joints) before making a [short test recording](docs.html#quest). Inspect its files to check that the app captured the head, hand or virtual object movements your study needs. If your study compares positions with a physical instrument, [set up a common spatial reference](#align-with-a-physical-reference-if-your-study-uses-one).

### Record the participant session and export the data {#record-the-task}

**Using trial labels, notes or event markers?** [Start and stop the recording in Companion](#control-the-researcher-panel-from-a-computer) so they can be matched to the saved session. To record in the headset, follow these steps.

1. **Start a fresh recording.** In **Researcher Panel → Session**, stop any test recording, then select **Start recording**. Check that the panel reports that recording is active.
2. **Help the participant put on the headset.** Give the participant the task instructions. If you want to hide the researcher controls, select **Participant Mode** before passing them the headset. The scene and data collection continue while the panel and hand launcher are hidden. Help the participant put on and adjust the headset, then check that they can see the scene before asking them to begin.
3. **Finish the session.** Take the headset back from the participant and put it on. If you used **Participant Mode**, hold **X and Y together on the paired left Touch controller** for about two seconds, then release both. Open **Session** and select **Stop recording**. Check that recording has stopped and the panel shows the last session ID.
4. **Download the data.** Keep the app open and the headset awake. On the computer, enter the full **Log download address** shown under **Researcher Panel → Session** in the browser’s address bar, including the number after the colon. It may look like `http://192.168.1.40:8080/`. Use the address shown in your app. Select **Download session ZIP** beside the session’s start time (UTC). [Check the files](#keep-the-complete-recording) before starting the next participant.

:::

::: {#guide-desktop .device-panel}

## Run a session on desktop {#desktop}

### Prepare the computer and the activity {#desktop-controls}

1. **Open the supplied desktop app.** Have a keyboard and mouse ready, plus speakers or headphones if the task uses sound. Press **H** to show the **Researcher Panel** if it is hidden. If you use [Companion](#control-the-researcher-panel-from-a-computer) on the same computer, choose **This computer** when connecting.
2. **Prepare the trial conditions.** For a [built-in scenario](examples.html#scenes), open **Setup**. Choose **Next: Compact** for smaller objects in a smaller area or **Next: Room Layout** for larger objects in a larger area. Press the scenario’s number key (**1–5**) and confirm if prompted. Layout and placement apply on the next load or reset. Select the preset under **Run** and set the initial view for your trial.

    To run a trial from your own software, [choose how to connect your controller](external-controllers.html#develop). Keep the appropriate built-in scenario active if your program controls it. To start with an empty scene, press **0** for **External OSC**, as in [Sound Orbits](python-controller.html#run).
3. **Check the participant’s controls.** Left-drag a movable object. Right-drag to orbit in the default orthographic view, middle-drag to pan and scroll to zoom. For a first-person task, select **Perspective** and check the starting viewpoint. Use **C** to recenter. In **Camera plane** drag mode, scroll while holding an object to change its depth.
4. **Check the data you need.** Make a [short test recording](docs.html#desktop) while moving an object and changing the view. Check the object’s path in `object_state.csv`. In `xr_embodiment.csv`, use `HeadPos*` and `HeadRot*` for the virtual camera’s position and orientation. In a mouse-and-keyboard session, `HeadSource` is `DesktopCamera` and `HeadTracked` is 0. The camera pose is still usable for viewpoint analysis. Both hand tracking flags are 0. Ignore the hand pose and pinch fields for those rows, even when the pose columns contain numbers. Follow mouse-driven object movements in `object_state.csv`.

### Record the participant session and export the data {#desktop-recording}

1. **Start a fresh recording.** If the panel shows **Stop CSV [L]**, click it to finish the previous recording. Click **Start CSV [L]** and check that the button changes to **Stop CSV [L]**. Each start creates a new session.
2. **Set the participant up at the computer.** Seat the participant at the computer with the mouse and keyboard and give them the task instructions. Press **H** to hide the panel or select **Session → Participant Mode** to hide the researcher controls, [hand joint display](#hand-joints) and status together. Data collection continues. Check that the participant can see the scene before asking them to begin.
3. **Finish the session.** Press **F8** to leave **Participant Mode**, or **H** to restore a hidden panel. Click **Stop CSV [L]** and leave the app open.
4. **Download the data.** On the same computer, enter the full address beside **Wi-Fi CSV Logs** in your browser’s address bar. It may look like `http://192.168.1.20:8080/`. Use the address shown in your app. Select **Download session ZIP** beside the session’s start time (UTC). [Check the files](#keep-the-complete-recording) before the next participant.

:::

::::

## Manage a session with Companion {#control-the-researcher-panel-from-a-computer}

[SpatialMAS Companion](companion.html) is an optional application in development. Check that your version of SpatialMAS supports the controls you need. For a guided example, [record a Crowd Avoidance trial](companion.html#first-trial).

1. **Connect before the trial.** Open SpatialMAS. In Companion, choose **Quest on Wi-Fi** for a standalone headset or **This computer** for desktop or Quest Link. [Test downloads and connect](companion.html#connect). Check the recorder and panel separately. Older versions may support recording without remote panel controls.
2. **Prepare the activity.** In **Run**, check **Active scenario**. To change it, open **Selected scenario**, choose an activity and select **Launch scenario**. Wait for the new active name. Give instructions and help the participant put on the headset. **Hide panel** leaves the hand launcher available. **Participant mode** also hides the launcher, researcher overlay and status. Confirm the participant can see the scene.
3. **Record in Companion.** In [Session](companion.html#session), enter a participant code and trial number. Leave **Download and verify after stop** selected. Select **Start recording** and wait for **Recording in progress** before asking the participant to begin. Use **Add marker** to note events. A marker reflects when Companion observed an event and may differ from the recording clock.
4. **Stop and check the result.** Choose **Stop recording** in Companion and wait for confirmation. Open [Library](companion.html#library), select the saved recording and check the ZIP and any markers. If a trial is still unattached, [save it for manual matching](companion.html#review) before closing Companion.
5. **Restore access.** Turn off **Participant mode** or choose **Show panel** if you only hid the panel. If the connection fails, hold **X and Y** together on the paired left Touch controller for about two seconds and release both, or press **F8** on the computer running SpatialMAS.

If a request stays pending, check the state in SpatialMAS before trying again. Losing the connection can leave recording active. SpatialMAS sends feedback to one destination. To keep Companion connected while running a compatible local program, use the [OSC bridge](companion.html#osc-bridge).

Before resetting or clearing a scene remotely, finish recording and check the next layout and centre. [Pausing a scene](companion.html#pause) leaves the recording active.

## Try Proximity Feedback {#proximity-feedback}

In Crowd Avoidance, a pyramid turns from blue through violet to gold as it approaches the participant’s head. Hands can push it away while it is still blue. The colour map leaves the movement and sound rules unchanged.

1. **Choose the pack.** In Companion, open **Run → Scenario packs → Try Proximity Feedback**. Alternatively, select **Install pack** and open `scenario-packs/proximity-feedback.json` from the extracted [researcher kit](downloads.html#researcher-kit).
2. **Prepare the scene.** Check the colour strip and settings. Select **Install colour map**, then **Load pack**. If already installed, load it from the list. **Next colour map** is a draft.
3. **Launch and confirm.** Connect to a compatible app. Stop any recording, hand replay or bridge. Check the centre in **Setup**, then choose **Launch pack** in **Run**. Wait for **Active colour map · Proximity Feedback v1.0.0**. If confirmation is missing, [check the connection and map](companion.html#scenario-packs) before trying again.

### Check the trial

Open **Session → Colour map and settings** before recording. After the trial, check the `scenario_pack` event in `session_events.csv` for the pack ID, version and actual colours. Keep the original pack, the recording ZIP and the adjacent Companion JSON together.

To compare with standard colours, stop recording and choose **Use standard colours → Reload scenario**. Keep the centre, Compact layout and settings the same, including all 16 pyramids. **Reset scene** keeps the active map.

For a slower activity with standard colours, install `scenario-packs/slow-crowd.json` from the kit. Choose **Install preset → Load preset**, then launch the scenario.

## Preview, record and replay hand joints {#hand-joints}

On compatible versions, open **Researcher Panel → Session → Hand joints**. The standard recording contains one pose per tracked hand in `xr_embodiment.csv`. Use the optional controls for the palm, wrist and fingers. A mouse and keyboard provide no physical hand measurements. You can still review a headset recording on desktop.

In [Companion’s hand monitor](companion.html#hand-monitor), **Stream hand joints** shows live movement and **Record hand joints** saves observations in the next recording. Check consent for each use. Enabling one does not enable the other.

| Control | What it does |
|:---|:---|
| **Record** | Adds `xr_hand_joints.csv` to the next session. **REC armed** means ready. Start the normal recorder to see **REC active**. This choice locks during any recording, including one started by OSC. |
| **Stream OSC** | Sends live joint data to the registered OSC receiver. You can switch it on or off during a recording or run it alone. Stopping a recording leaves the stream running. |
| **Show skeleton** | Lets you preview tracking on its own or hide the overlay while collecting data. It normally comes on for the researcher when either output is selected. |

**Record** and **Stream OSC** start off. The settings carry across scenario switches. Check them before each trial. **Close** in XR and **H** on desktop hide the panel and its hand icon. Recording and streaming continue. Reopen the panel to check their status.

Look beside the **OSC IN / OUT** lights on any researcher tab. A red hand with a dot means the session is recording joints. A cyan hand with waves means joint streaming has a destination. A cyan hand with waves and a red dot means both. Colours follow the skeleton settings. The icon stays hidden for preview alone, an armed recorder, or a stream waiting for a destination unless the other output is active. It indicates output mode only. Check **Session** for tracking gaps and check your OSC receiver for delivery.

<details class="hand-tools">
<summary>How do I check hand tracking before the trial?</summary>

1. **Test the intended setup.** Enable hand tracking, put down the controllers and select **Show skeleton**. Check standalone Quest and Quest Link separately if you use both. Joint availability, source labels and hand scale can differ between runtimes.
2. **Move one hand at a time.** Spread your fingers, bend the index finger and touch the thumb to each fingertip. Look for the matching movements over the translucent hand. The default skeleton is pale for preview, red for recording, cyan for streaming, and cyan with red joints for both. Dim colours indicate a configured output awaiting activation. The panel gives the exact state.
3. **Read each side.** For example, `L Optical 23/26 partial 67 Hz · 2 gaps` means 23 left-hand poses are valid now. The rate counts fresh updates with at least one valid joint during the recent measurement window. A gap counts a period of incomplete tracking or an interruption in updates. **26/26** describes availability. It gives no guarantee of positional accuracy.
4. **Rehearse a loss.** Move one hand out of view, then bring it back. Missing joints and their connecting bones disappear. **partial** means some poses remain. **lost** means none remain. An exclamation mark and highlighted text warn of loss lasting roughly half a second. If tracking stays poor, bring both hands into view, separate overlapping fingers and check that hand tracking is active.
5. **Make a test recording.** Select **Record**, then **Start recording** in XR or **Start CSV [L]** on desktop. Repeat the movements, stop the recording and [download the session ZIP](#keep-the-complete-recording). Check for both valid rows and the deliberate gap. If the joint file is absent, check **Record** before starting a new session. Enabling preview or streaming alone leaves the file out.

**Check alignment in the poses your study uses.** In passthrough, compare the skeleton with the physical fingers while turning the palm, back and side of the hand toward the headset. In a Quest 3 Link trial, alignment looked better with the back of the hand facing the headset. Results can vary with orientation. Neither the translucent hand outline nor a complete skeleton establishes anatomical accuracy. For precision tasks, validate against an independent physical reference.

**Optical** identifies a hand the runtime reports as tracked without a controller. When the source is **Controller**, the app excludes controller animation from the finger measurements. **Unknown** means the runtime did not identify the source reliably. Valid poses can still appear under **Unknown**. If the study requires confirmed optical input, use only the **Optical** observations and document the input method.

</details>

<details class="hand-tools">
<summary>How do I stream hand joints directly to another program?</summary>

For a direct connection without Companion, start the receiving program on your computer. Follow the [OSC connection guide](connect.html#connection) to send `/connect` to the app with the computer’s reply IP and listening port. Check for `/test/alive/` with `OK`, then enable **Stream OSC**. The app has one feedback destination. A later connection test or an agent command that supplies a new reply address can redirect the stream.

- **OSC waiting for destination** means the app needs a registered receiver. Repeat `/connect` with the correct reply address.
- **OSC active** means the app is sending. Check arrival at the receiver, including its listening port and firewall settings. Look for `/xr/hands/joints/left` and `/xr/hands/joints/right` at a target of 25 updates per second. The two messages share an observation number and time. UDP packets can be lost. Positions and radii use millimetres on OSC and metres in the CSV. The existing `/xr/hands/pose` message stays separate.
- A controller can set `/xr/hands/joints/record` and `/xr/hands/joints/stream` with integer 1 or 0. Send `/xr/hands/joints/get` without arguments to request `/xr/hands/joints/state` and `/xr/hands/joints/quality`. While streaming, periodic quality reports target four per second. Use `/recorder/start` and `/recorder/stop` separately for the session. Turn **Stream OSC** off when finished.

</details>

<details class="hand-tools">
<summary>How do I replay recorded hand movements in SpatialMAS?</summary>

1. Stop recording and choose **Session → Replay saved session**. Use **Previous** and **Next** to find the session’s UTC folder name. Select **Load** and wait for indexing to finish. While a session is loading or loaded, recording stays disabled, even when replay is paused.
2. Choose **Play** or **Pause** and select **0.25×**, **0.5×**, **1×** or **2×**. Drag along the timeline to seek. In XR, hold the pinch or trigger while dragging. **Step back** and **Step forward** move one observation. Seeking and stepping pause playback.
3. Check the **L** and **R** tracks. The default left skeleton is cyan and the right is violet. Amber marks gaps on the affected track. Partial hands show only the available joints. Playback leaves breaks across tracking-frame changes and intervals longer than 100 ms. The clock starts at the first joint observation.
4. Choose **Exit replay** before starting a new recording. Replay draws the saved skeletons at their original world positions. It cannot grab objects, reconstruct the scene or send recorded poses to OSC. An independently enabled stream still carries live input. If you see no hands, check the timeline for gaps and look towards the recorded location.

**No joint sessions** means the app found no local joint files. To review a Quest export on a Windows desktop, extract the ZIP. Copy the dated session folder containing `xr_hand_joints.csv` into the desktop app’s log folder, usually `%USERPROFILE%\AppData\LocalLow\uio\SpatialMAS\SpatialMAS_Logs`. Keep the original folder name and avoid overwriting another session. Select **Refresh** in the replay chooser. If the app reports an unsupported file or invalid sample, try an unedited copy from the original ZIP.

</details>

## Check your session files {#keep-the-complete-recording}

The ZIP contains measurements and event logs. If your protocol needs video or a recording of the sound heard by the participant, capture that separately. Extract the ZIP and keep the six standard files and any optional joint file together. In `session_metadata.json` inside the ZIP, look for `sessionId` (the recording identifier) and `startedUtc` (the start time in UTC). Open a CSV file in a spreadsheet and check for data rows below the headings. Analyse the data according to your needs. For example, if the participant moved a cube, follow its `Id` in `object_state.csv` across successive samples.

**Saved with Companion?** Copy the whole folder from [Library](companion.html#library). The JSON file beside the ZIP holds the local review and any linked notes, labels and markers. Keep it with the ZIP. The `session_metadata.json` file inside the ZIP describes the SpatialMAS recording.

See the [Data Dictionary for Session Files](recording-data-dictionary.html) for the fields in each file.

| File | What it tells you |
|------|-------------------|
| `session_metadata.json` | The session identifier, recording format, starting configuration and how to interpret coordinates. |
| `xr_embodiment.csv` | Quest records the participant’s head and tracked hand positions and orientations. Desktop records the virtual camera’s position and orientation. Both include timing, tracking flags and scene information. |
| `xr_hand_joints.csv` (optional) | Both hands’ joint observations, sources, availability and gaps when **Hand joints → Record** was selected before the session. |
| `object_state.csv` | Which objects were present and their recorded positions, orientations and dimensions at each sample. |
| `session_events.csv` | When the app logged changes such as a scene switch, preset change or tracking-origin update. |
| `calibration.csv` | The starting spatial reference and its revisions during the session. |
| `osc_traffic.csv` | The incoming and outgoing Open Sound Control messages logged during recording. |

If the download page doesn’t open, enter the address displayed by the running app and check that the computer can reach it. Some Wi-Fi networks block communication between devices. If the ZIP button is missing, stop recording and refresh the page.

## Data Dictionary for Session Files {#recording-data-dictionary}

Open a filename to see its fields. In the PDF, the descriptions are expanded. Fields grouped on one row are separate columns or keys in the export.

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
| `handJointSchemaVersion`, `handJointSampling` | Present when joint recording is enabled. Identify the optional joint format (version 1), update timing and independent sample sequence. The session format remains version 2. |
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
| `handJointRecordColor`, `handJointStreamColor`, `handJointPreviewColor` | Researcher skeleton colours for recording, live OSC and preview. |
| `handJointReplayLeftColor`, `handJointReplayRightColor` | Colours for the left and right replay skeletons. |
| `handJointMarkerRadiusMeters`, `handJointBoneRadiusMeters` | Drawing sizes in metres. For the runtime’s joint radius estimates use the joint CSV. |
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
<summary>xr_hand_joints.csv · Optional palm, wrist and finger observations</summary>

One row contains both hands, with 26 joint positions and orientations per side when fully available. The app samples the XR Hands **Dynamic** update. It skips duplicate updates made for rendering. If updates stop entirely, the app writes empty observations about every 100 ms while it is running. Preserve these gaps. Blank measurements mean unavailable, and a numeric zero can be a real coordinate.

| Field | What it records |
|:---|:---|
| `SessionId`, `SchemaVersion` | Identifier for the session and the joint file’s own format version (1). |
| `TimestampISO`, `ElapsedMs`, `Frame` | UTC logging time, milliseconds on the session clock and Unity frame number. These describe when the app observed the data. Hardware capture time can differ. |
| `SampleId` | Independent joint observation number. A streamed observation uses the same number for the two OSC hand messages and its CSV row. This sequence can continue across sessions. |
| `TrackingRevision`, `CalibrationRevision` | Tracking frame and reference versions. Look up `tracking_frame` in `session_events.csv` and the matching `Revision` in `calibration.csv` for this session. |
| `CoordinatesValid` | Use 1 for physical analysis. This checks scale. Check the hand source and individual joint availability separately. |
| `L_source`, `R_source` | Each hand’s reported source, `Optical`, `Controller` or `Unknown`. |
| `L_updated`, `R_updated` | 1 when the app accepted a fresh tracked-hand update for that side. Check the required joint’s validity, too. |
| `L_valid_mask`, `R_valid_mask` | A set bit indicates that the corresponding joint has a usable position and orientation. |
| `L_fidelity_mask`, `R_fidelity_mask` | A set bit means the provider flagged a valid pose as high fidelity. A clear bit can mean this flag is unavailable. Neither value quantifies measurement error. |
| `L_radius_mask`, `R_radius_mask` | A set bit identifies an available radius, independently of pose validity. |
| `L_hand_scale_sensor`, `R_hand_scale_sensor` | Optional dimensionless scale estimated by the runtime. |
| `L_hand_scale_current`, `R_hand_scale_current` | Optional dimensionless scale used by the runtime. Recorded positions already include runtime scaling. Do not multiply them again. Leave blanks missing. |
| `*_x_m`, `*_y_m`, `*_z_m` | Joint position in world metres. X points right, Y up and Z forward. For example, `R_IndexTip_y_m` is the right index fingertip’s world height. |
| `*_qx`, `*_qy`, `*_qz`, `*_qw` | World orientation of that joint as one quaternion in X, Y, Z, W order. |
| `*_radius_m` | Joint radius in metres when available. |

The file contains 439 columns. After the session and tracking fields, each joint has eight columns, first for the left hand (`L_`) and then for the right (`R_`). In the table, replace `*` with the side and joint name. For example, `R_IndexTip_x_m` gives the right index fingertip’s X coordinate in metres.

Each mask uses OpenXR joint numbers as bit positions, starting at 0. The order is palm 0, wrist 1, thumb 2–5, index 6–10, middle 11–15, ring 16–20 and little finger 21–25. Each finger runs from metacarpal through proximal, intermediate and distal joints to the tip. The thumb has no intermediate joint. Check bit 10 of `R_valid_mask` before using the right index fingertip. See [hand joint feedback](osc-api.html#joint-feedback) for the differences between live and saved observations.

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
| `scenario_pack` | Identifies the colour map in use when recording starts. `packId`, `packVersion` and `packName` identify the add-on. `formatVersion` identifies the pack format and `scenarioId` identifies the scene. Each group of six digits in `colourMapRgb8` is one hexadecimal RGB colour, ordered from distant to near. |
| `scenario_pack_unloaded` | The scene stopped using the colour map during recording. The payload is an empty JSON object. |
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
| `Arguments` | Ordered argument values rendered as text in a single CSV field. Values are comma-separated and can be empty. Numbers may be rounded for text output. The outgoing left and right joint messages log only `SampleId`. Enable joint recording to save their measurements. |

</details>

<!-- recording-fields-end -->

## Use the recorded data

Start with a question about the activity. For example, you could compare the virtual paths of two objects, measure how long a participant held the viewpoint in one direction, or compare tracked hand movement before and after a scene change. Choose the rows and fields that represent the measurement on the device you used.

- **Match samples.** Join the embodiment and object tables using both `SessionId` and `SampleId`. One embodiment sample can have many object rows. Follow an individual object using its type and ID within the relevant scene and trial.
- **Align joint data by time.** Select the same `SessionId` and compare `ElapsedMs` across files. Joint and body sample numbers are independent. Never join them by `SampleId` or row number. For a fingertip-to-object distance, find the closest valid object observation in time, check the time difference against your study’s tolerance and exclude pairs spanning a tracking change or gap.
- **Measure elapsed time.** Use `ElapsedMs` to calculate durations. Body and object sampling targets 50 samples per second by default, with at most one observation per rendered frame. Joint updates have their own timing. Actual intervals can vary.
- **Check tracking quality.** For physical head or hand movement, keep samples with valid coordinates and the relevant tracking flag set to 1. Inspect gaps before computing distances or speeds. Use the camera pose for desktop viewpoint analyses.
- **Identify trial conditions.** Scene switches and preset changes can occur within a recording. Compare the events and scene context with your study notes to select the intended intervals. To record another trial separately, stop the current recording and start a new one.

For a worked example, the [browser analysis workbook](handbook.html#workbench) compares a tracked right hand with the nearest moving object in two [Crowd Avoidance](crowd-avoidance.html) recordings. You can also choose the embodiment and object CSVs from one of your own headset sessions. The browser processes the files on your computer. In the [offline researcher kit](downloads.html#researcher-kit), open **analysis/index.html**.

### Align with a physical reference if your study uses one

When you compare SpatialMAS data with another tracking system, choose a point and orientation that both systems can observe. On Quest or desktop, open **Researcher Panel → Setup → Calibration reference**. Select **Unlock**, move and rotate the marker to align it with your reference, check **Pose details**, then select **Lock**. You can hide the marker afterwards. The recorded positions, including individual joints, use world coordinates. Match each sample’s calibration revision to the reference pose in the calibration file when transforming data into another coordinate frame.

Check alignment again after the headset wakes or the tracking origin changes. The newer reference controls still need feedback from headset sessions. For timing comparisons with external sensors or measured sound onset, establish a shared timing reference for those instruments separately.

## Scenes in the installed app

Use the scene and preset names shown in your delivered build. These examples illustrate activities you can select for a session.

- **1 · [Crowd Avoidance](crowd-avoidance.html).** Move among virtual pyramids and observe changes in their motion and sound.
  - [Try Proximity Feedback](#proximity-feedback) to change how the pyramids show head distance.
- **2 · [Swarmalators](swarmalators.html).** Move a coloured cube and listen as the rhythms of neighbouring objects change.
- **3 · Attractors.** Move a cyan attractor or a red repeller to change the paths of nearby objects.
- **4 · [Musical Encounters](musical-encounters.html).** Bring two red cubes close together to sustain a note. Move the green diamond to reposition the arena and its moving spheres.
- **5 · Self-Assembly.** Grab cubes and dock them face to face to build a structure.
- **0 · External OSC.** Choose this empty scene for an external controller that creates objects, such as [Sound Orbits](python-controller.html).

### Use an optional controller

To control a scene with another program, see [What is OSC?](what-is-osc.html) and the [direct connection guide](connect.html). Run the controller on your computer. If it changes an existing scene, open that scene first. If it creates the scene, choose **External OSC**. The [standalone Sound Orbits example](python-controller.html) includes the Python source, commands and expected feedback. To keep Companion connected, use the separate [Sound Orbits bridge example](companion.html#sound-orbits).

In [Sculpt the Swarm](companion.html#sculpt-the-swarm), a participant uses their hands to move 40 spheres. Compare motion alone, motion with light, motion with sound and motion with both. In the combined condition, the spheres producing sound light up.

For a timing task, [Polyrhythms](companion.html#polyrhythms) lets the participant clap in time with moving cursors. Pause the scenario to hold the score and task clock while the recording continues. The bridge examples are supplied separately from the researcher kit. Check consent and the required hand and audio permissions before the trial.
