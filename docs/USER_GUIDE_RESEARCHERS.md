# Run a participant session

SpatialMAS researcher handbook for the 0.1.0 research prototype and recording schema 2. Use the app build supplied for your device. A first practice run takes you from choosing a scene to opening its recording on your computer.

## Choose your equipment

- **To measure a physical reach**, use the delivered headset app on a compatible hand-tracking headset. Enable hand tracking, launch SpatialMAS and check that you can see your hands and pinch a movable cube. On a configured Quest, the app requests mixed-reality passthrough. Turn your head and listen to an object from two positions to check spatial sound.
- **To study desktop interaction**, launch the delivered desktop app and use a keyboard and mouse. You can move the camera, manipulate objects and record their paths. A desktop camera and pointer do not measure the participant’s physical head or hand. For the hand-distance exercise on a desktop, use the supplied example recordings or files recorded on a headset.
- **To collect the files**, have a computer with a browser on the same trusted lab network as the app. For a standalone headset handoff, have the paired left Touch controller ready and practise recovering researcher access before the participant arrives.

## Set up the scene

1. **Open the controls.** On the headset, touch the raised launcher on the back of your left hand with your right index finger for about one second. Point and pinch to select a control, or aim a tracked controller and press its trigger. The panel header shows the active scene, simulation state and recording status. On desktop, use the on-screen researcher controls.
2. **Choose the layout.** In the headset’s **Setup** tab, select **Next: Compact** or **Next: Room Layout**. Use **Spawn Next Scenario Here** if you want the next scene to appear ahead of you. These settings take effect on the next load or reset. In **Run**, select a scene and confirm the switch, or choose **Reset Scenario** to reload the current one. On desktop, a number key selects the scene.
3. **Set the trial conditions.** Choose a preset if available and check the group’s position and motion. Write down the scene, physical layout, preset and any speed setting you use for the trial. Changing layouts can change object sizes and default speeds. For example, Crowd Avoidance starts at 0.65 m/s in Compact and 1.2 m/s in Room Layout.
4. **Position the panel.** In the headset, aim at the title or a blank area until the four-arrow marker appears. Pinch and hold to move the panel sideways, up, down, closer or farther away. Release to place it. Choose **Pin in room** or **Follow user**. **Recenter** brings the panel back in front of you. To close or recall it in researcher mode, repeat the hand-launcher gesture.

### Align with a physical reference if your study uses one

For a hand-to-object distance within SpatialMAS, both positions already share a coordinate frame. For comparison with an external tracking system, identify a physical reference point and orientation that both systems can observe.

In **Setup**, unlock the calibration reference. Use **Move** to place the marker on the reference point. Use **Rotate** to align its axes by twisting your hand on the marker or dragging an axis ring on desktop. For quarter-turns, select **Local** or **World**, choose an axis and press **−90°** or **+90°**. Check **Pose details** and lock the reference. You can hide the marker and keep its frame active.

The reference starts visible and locked at world zero. Each change is recorded as a revision. Raw poses stay in world coordinates. For external analysis, use the calibration revision recorded with each sample and check alignment again if the tracking origin changes. Synchronise external clocks separately. Quest room alignment after headset wake has been checked on device. The newer reference controls have passed focused software checks and are awaiting headset feedback. Verify alignment in your own setup before collecting participant data.

## Record the task

**Headset.** Open **Session** and check the status. If a practice recording is running, select **Stop recording** to finish it. Select **Start recording** to begin a fresh participant session. In Crowd Avoidance, for example, ask the participant to reach one hand into the moving group, pause, then withdraw it.

**Participant handoff.** Select **Participant Mode** to hide the panel and its hand launcher. Simulation and recording continue. To recover the panel on a standalone Quest, hold **X and Y together on the left Touch controller** for about two seconds, then release both. With a keyboard attached to the computer running the app, use **F8**. In **Session**, select **Stop recording** when the task is complete.

**Desktop.** Use **Start CSV [L]** or press **L**. Ask the participant to do the desktop task, for example dragging a cube from the centre to the edge of the group. Choose **Stop CSV [L]** or press **L** again to finish. Each start creates a separate session.

Switching scenes clears the current objects and their audio. The active recording, calibration and OSC connection continue across the switch. A session can therefore contain several scenes or presets. Use the events file to locate trial boundaries.

## Keep the complete recording

1. Stop the recording. Leave the app running and the headset awake. Read the Wi-Fi download address from **Session** on the headset or the desktop researcher display.
2. Open that address in the lab computer’s browser. The app serves the files over HTTP to devices that can reach it. Use a trusted lab network.
3. Find the session by its UTC timestamp and choose **Download session ZIP**. If the button is missing, confirm recording has stopped and refresh the page. Extract the archive and keep all six files together.

- **session_metadata.json** lists the session ID, recording schema, file inventory, configuration and coordinate conventions.
- **xr_embodiment.csv** contains head and hand poses, tracking flags, scenario and layout context, and calibration and tracking revisions.
- **object_state.csv** contains the positions, orientations and dimensions of agents, boundaries and arrows sampled alongside the participant.
- **session_events.csv** records changes such as scene switches, parameter or preset changes, and tracking events.
- **calibration.csv** contains the initial calibration reference and its revisions.
- **osc_traffic.csv** records incoming and outgoing Open Sound Control messages.

## Analyse a reach

On the website, open **Docs → Analyse a recording**. For the offline exercise, extract the researcher kit on your lab computer and open **analysis/index.html** in your browser.

Select **My SpatialMAS recording files**. Choose **xr_embodiment.csv** and **object_state.csv** from the same headset session. Older exports may include the session ID in their filenames. The browser processes the files on your computer. To practise using the two supplied recordings, choose **Example · Crowd Avoidance**.

The lesson joins rows on `SessionId` and `SampleId`, keeps valid coordinates and tracked head and right-hand samples, and finds the distance from the right hand to the nearest agent centre. The results give the smallest distance in each occupied half-second. One close sample can qualify an interval. A centre distance by itself does not establish physical contact.

For your own analysis, use `ElapsedMs` for timing. The recorder targets 50 Hz and can take at most one sample per frame. Positions and dimensions are in metres, in world axes X right, Y up, Z forward. World rotations are quaternions in `x,y,z,w` order. Separate trials by their recorded scene, layout and events before comparing conditions.

## Scenes in the installed app

The current prototype defines five built-in simulations and a separate external-control mode. Check the **Run** menu in your delivered build for its available scenarios. Crowd Avoidance, Swarmalators and Musical Encounters also have simplified browser examples.

- **1 · Crowd Avoidance.** Extend a hand towards the moving pyramids to see them steer away. A pyramid’s sound pulses faster as it approaches the headset.
- **2 · Swarmalators.** Move a coloured cube and follow the rhythm of its neighbours. Aim at a distant cube and pinch when the faint grab ray appears to bring it to your hand. Presets include **Static Sync** and **Static Async**.
- **3 · Attractors** (Orbital Attractors & Repellers). Move a cyan attractor to change the centre of nearby orbits. A red repeller can reverse the direction of an orbiting sphere.
- **4 · Musical Encounters.** Bring either red cube close to another object. The cube’s halo turns yellow and a note sustains while a neighbour stays in range. The green diamond moves the arena and its autonomous spheres together. The red cubes stay where you placed them.
- **5 · Self-Assembly.** Grab and dock cubes face to face to build a structure, then listen as its connected cubes play together.
- **0 · External OSC.** Select this empty scene for an add-on that creates its own objects, such as Sound Orbits. A controller that changes a built-in scene needs that scene active instead.

## Desktop controls

- **Look and move.** The desktop starts in an isometric **Orthographic** view. Right-drag to orbit, middle-drag to pan and scroll to zoom. Choose **Perspective** to look around with right-drag or use **F** for cursor lock. Move with **W/A/S/D** or the arrow keys, and **E/Q** for up/down. Hold **Shift** to move faster or **Ctrl** for fine motion. **C** resets the camera.
- **Manipulate objects.** Hover to see the object ID and position. Left-drag a movable object, or hold **Alt** while dragging an autonomous agent. In **Face plane**, the highlighted face sets the two movement axes. In **Camera plane**, scroll while holding an object to change depth, or press **R** while holding an agent to turn it 90°.
- **Control the scene.** Use **0–5** to select a scenario, **Space** to pause or resume, and **R** with no object held to reset. **I** toggles agent IDs, **H** toggles the controls, and **Tab** or **M** switches MR/VR display modes. The desktop MR view uses a grid preview.

## Use an optional controller

In the researcher kit, open **osc-starter/README.txt** to check the connection and adjust the sphere count in Musical Encounters. If you received this starter separately, extract it first. For Sound Orbits, open a terminal in the folder containing **sound-orbits.py**. Use `python3 sound-orbits.py --preview` to rehearse offline (on Windows, use `py -3`). For a live run, select **External OSC** in SpatialMAS, then run `python3 sound-orbits.py --host HEADSET_IP --reply-ip LAPTOP_IP`, replacing both names with the lab devices’ addresses.

Keep the computer and headset on the same trusted network. Use the app’s IP as the destination and the computer’s Wi-Fi IP for replies. A handshake directs the app’s outgoing feedback to that computer. Reconnect your usual controller afterwards. Use **Show Diagnostics** in **Session** to inspect traffic while troubleshooting. For help with a delivered build or add-on, email **support@spatialmas.com** with the device, scene and step where you need assistance.
