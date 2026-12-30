# SpatialMAS — Built-In Scenarios & Procedural DSP Audio (`SCENARIOS_AND_AUDIO.md`)

## 1. Native C# Procedural DSP Synthesizer (`NativeDspSynthesizer.cs`)

Each agent in SpatialMAS carries a dedicated 3D `AudioSource` (`spatialBlend = 1.0`) driven by [`NativeDspSynthesizer.cs`](../Assets/_SpatialMAS/Runtime/Audio/NativeDspSynthesizer.cs) inside Unity's real-time audio thread (`OnAudioFilterRead`).

### Signal Chain
```mermaid
flowchart LR
    Osc["PolyBLEP Oscillator\n(0:Sine, 1:Square, 2:Saw, 3:Triangle)"] --> Env["ADSR Envelope\n& Velocity Gain"]
    Env --> LPF["12 dB/oct Biquad LPF\n(Cutoff CC 93, Q CC 18)"]
    LPF --> Rev["Schroeder Comb+Allpass Reverb\n(Wet Mix CC 19)"]
    Rev --> Spat["Unity 3D Audio\n(Panning / Distance Rolloff)"]
```

1. **PolyBLEP Anti-Aliasing**: Square and Sawtooth waveforms apply Polynomial Bandlimited Step (`PolyBlep`) correction around phase discontinuities ($t = 0$ and $t = 0.5$) to eliminate harsh digital aliasing at higher MIDI notes.
2. **Hybrid Note-On & Continuous Drone Mode**:
   - Standard MIDI scripts trigger `NoteOn (1)` and `NoteOff (0)` via `/agents/audio/synth/note`.
   - Continuous scripts set `CC 2` (Frequency Hz) and `CC 16` (Gain) without `NoteOn`. These may arrive in either order. Positive gain starts/resumes the tone after frequency control is selected; a note message returns the voice to note-driven ADSR behavior.

The proxy owns the single active `AudioListener`. Head lock follows the physical camera, and unlocking lets OSC change the listening pose. The synth multiplies Unity's mono carrier by the generated waveform, preserving the per-channel panning and distance gain already applied to the carrier. Bell and Click clips use their own 3D source.

SpatialMAS uses Unity's built-in 3D mixing with **Spatial Blend** set to 1 and logarithmic distance rolloff. The separate **Spatialize** checkbox routes a source through the spatializer plug-in selected in Project Settings > Audio. The project uses the built-in stereo mix and currently ships without a binaural HRTF plug-in.

---

## 2. Built-In No-Code Interactive Scenarios

### Scenario 0: External OSC Controller Mode (`ExternalOscScenario.cs`)
Pure transceiver mode on UDP port `6011` for external Python, Cycling '74 Max, or C++ scripts. Switching here clears the outgoing world. Send your objects after loading External OSC.

### Scenario 1: Crowd Navigation & Human Avoidance (`CrowdAvoidanceScenario.cs`)
Implements the behavioral psychology & architectural crowd navigation use case from the *SpatialMAS* Grant Proposal:
- **Kinematics**: Combines Reynolds Boids ($\mathbf{F}_{\text{sep}} + \mathbf{F}_{\text{align}} + \mathbf{F}_{\text{coh}}$) with **Helbing's Social Force Model** around the XR user's physical head (`MainCamera`) and hands:
  $$\mathbf{F}_{\text{human}, i} = A_{\text{rep}} \exp\!\left(\frac{R_{\text{personal}} - \|\mathbf{x}_i - \mathbf{x}_{\text{user}}\|}{0.35 R_{\text{personal}}}\right) \frac{\mathbf{x}_i - \mathbf{x}_{\text{user}}}{\|\mathbf{x}_i - \mathbf{x}_{\text{user}}\|}$$
- **Sonification**: Proximity to the human participant shifts each agent's color from Calm Teal to Alert Coral, opens its Biquad LPF cutoff (`900 Hz` $\to$ `6500 Hz`), and accelerates rhythmic pulses quantized to a D-minor 9th chord.

#### Runtime colour maps

**Proximity Feedback** is a data-only add-on for Crowd Avoidance. Use **Run → Scenario packs → Try Proximity Feedback** in Companion or choose **Install pack** and select its separate `examples/proximity-feedback.json` file. Review the strip from distant to near. Select **Install colour map**, **Load pack**, then **Launch pack** after checking the centre. Wait for the active map name and version. No Python, hand streaming or recording is needed to use the pack.

The example sets Compact layout, 16 pyramids, 0.65 m/s, 0.65 m personal space and 1.5 repulsion. Each pyramid changes from blue through violet to gold as it approaches the participant’s head. The map uses the existing proximity value `clamp01(1 − distanceToHead / max(0.2 m, 1.6 × personalSpace))`. In the example the first pixel applies at 1.04 m and beyond. Halfway along the strip corresponds to 0.52 m. The last pixel applies at zero distance. Intermediate values interpolate adjacent RGB samples. Hand avoidance, spatial sound, pulse timing and movement use their ordinary rules.

The application decodes a one-row RGB8 image at runtime. Changing the image in a separately supplied pack requires no player rebuild. The map remains active after disconnect, pause, reset and agent-count changes. To compare with the standard colours at the same settings, choose **Use standard colours → Reload scenario** in Companion. In the headset select **Crowd Avoidance** again and confirm. Clear or switch scenes to release the map. Removing the saved file from Companion has no effect on an active scene.

The headset logs the confirmed ID, version, name and actual pixels in a `scenario_pack` event in `session_events.csv`, including when recording starts after launch. A map removed during recording produces `scenario_pack_unloaded`. The base scene keeps ID 1. For reproducible comparisons keep the original pack, check the layout and centre, and record any subsequent parameter changes.

### Scenario 2: 3D Swarmalators (`SwarmalatorsScenario.cs`)
Couples 3D spatial attraction/repulsion ($J$) and Kuramoto phase synchronization ($K$):
$$\dot{\mathbf{x}}_i = \frac{1}{N-1} \sum_{j \neq i} \left[ \frac{\mathbf{x}_j - \mathbf{x}_i}{\|\mathbf{x}_j - \mathbf{x}_i\|} \big(1 + J \cos(\theta_j - \theta_i)\big) - \frac{\mathbf{x}_j - \mathbf{x}_i}{\|\mathbf{x}_j - \mathbf{x}_i\|^3} \right]$$
$$\dot{\theta}_i = \omega_i + \frac{K}{N-1} \sum_{j \neq i} \frac{\sin(\theta_j - \theta_i)}{\|\mathbf{x}_j - \mathbf{x}_i\|}$$
Includes 5 macro-state presets (*Static Sync*, *Static Async*, *Static Phase Wave*, *Splintered Phase Wave*, *Active Phase Wave*) and interactive user-grabbable cube swarmalators.

### Scenario 3: Orbital Attractors & Repellers (`AttractorsRepellersScenario.cs`)
Autonomous spheres orbit in spherical coordinates $(r, \theta, \varphi)$ around user-grabbable **Cyan Attractor Cubes**. Entering a **Red Repeller Cube** field reverses orbital velocity once, with exit hysteresis before another reversal. Speed parameters and presets immediately rescale existing angular velocities. Agents periodically broadcast their orbital phase via expanding `/agents/localcomm` wavefront spheres.

### Scenario 4: Musical Encounters (`MusicalEncountersScenario.cs`)
Musical Encounters starts with five constant-speed spheres that pick a new inward direction at the boundary, and two red cubes that the user can place inside or outside it. The translucent detection radius is 30% of the arena radius. A sphere's detection field changes from cyan to blue when it detects a neighbor, and a cube's field changes from red to yellow.

Each agent sustains one pitch while it has at least one neighbor in range. The pitch depends on distance from the arena center and the agent's assigned scale and octave range. Crossing into a new pitch band replaces the note. When the last neighbor leaves, the note releases. Agent speed controls the reverb amount on each note onset or pitch change.

Grab the green diamond to move the arena. Each autonomous sphere is simulated relative to the arena center and follows its translation. The two musical cubes stay in place. The boundary's OSC position address accepts commands and reports its center during user motion. You can configure the handle's shape, color, and offset from the center. See [boundary handle control](OSC_API_SPECIFICATION.md#move-a-boundary-with-a-handle).

### Scenario 5: Self-Assembly (`SelfAssemblyScenario.cs`)
Cubic agents with 6 orthogonal face connection slots (`+X, -X, +Z, -Z, +Y, -Y`):
- **8-State Machine**: `Wandering` (Orange) $\to$ `WanderingAndDetecting` (Cyan) $\to$ `ToJoin` (Green) $\to$ `Joined` (Blue), plus interactive states `WanderingWithUser` (White), `JoinedWithUser` (Purple), and `Frozen` (Magenta).
- **Coupled Musical Phasors**: When cubes dock at $90^\circ$ orthogonal face slots, their internal musical phasors ($\psi \in [0, 1)$) synchronize to the root structure, stepping sequentially through connected face slots to play polyrhythmic pentatonic melodies whose Attack/Release times grow lusher as the structure size increases.

Docking applies cube rotations to the visible entities. Detachment rebuilds parent/root membership for each remaining connected structure so separated cubes stop following old parents.

## 3. Explicit Physical Layouts

All simulation state uses world meters. Choose Compact or RoomScale for the next load/reset; neither is a global coordinate multiplier. Next-center changes affect only subsequent spawning. Physical user repulsion and pinch/grab distances remain independently specified in meters.

| Scenario | Compact | RoomScale |
| --- | --- | --- |
| Crowd | Agent dimension .064 m; arena radius 1.3 m; initial speed .65 m/s | .16 m; 3 m; 1.2 m/s |
| Swarmalators | Sphere diameter .056 m; cube edge .07 m; model interaction length .5 m | .12 m; .15 m; 1.5 m |
| Attractors | Sphere diameter .056 m; cube edge .0812 m; orbit radius .22–.36 m; repeller radius .25 m | .12 m; .18 m; .7–1.1 m; .65 m |
| Musical Encounters | Sphere diameter .07 m; cube edge .091 m; boundary radius 1 m; initial speed .65 m/s | .14 m; .182 m; 2.5 m; 1.1 m/s |
| Self-Assembly | Cube edge .084 m; arena radius .9 m | .15 m; 2 m |

Live speed/behavior parameters are explicit experimental settings. Reset preserves active behavior parameters when the physical layout is unchanged. Switching layout selects its dimensions and layout-dependent motion defaults, including Crowd and Musical Encounters speed; other settings such as Swarm coupling, Attractor angular speed, and assembly tempo/maximum structure size persist. Agent size means the full primitive/unit-mesh dimension; a sphere radius is half its diameter. Boundary radius/full-extents signatures remain documented separately in the OSC specification.

Swarmalator dynamics use world-meter positions and an explicit interaction-length model parameter to express dimensionless coupling distances; it does not alter coordinate conversion or participant properties. Camera/listener rolloff is physical world-space audio. Calibration metadata permits external analysis without rebasing the simulation.

### Check recorded dimensions automatically

You can also pass a parent folder to check all immediate recording subfolders and print a combined summary. For example, run `python .\ExternalTools\check_recording_layout.py .\ExternalTools\musical_encounters_example`. Subfolders containing either recording CSV are checked, including incomplete exports. Other subfolders are ignored. Checking continues if one recording fails or is incomplete. The combined exit code is 2 if any recording is incomplete, otherwise 1 if any fails, otherwise 0.

Download and extract a recording folder containing `object_state.csv` and `xr_embodiment.csv`. From the repository root, run the following command with your folder path.

```powershell
python .\ExternalTools\check_recording_layout.py "C:\path\to\recording-folder"
```

The checker uses Python's standard library and reads the layout table above. It joins records by SessionId and SampleId, so one recording may contain several scenarios or layouts. It supports the older filenames that include a session suffix. It compares all three recorded mesh dimensions with the table and converts boundary radii into diameters. The default absolute tolerance is 1 mm, adjustable with `--tolerance-mm 0.5`.

Output groups checks by scenario, layout, object kind, and shape. Exit code 0 means all comparable recorded dimensions passed, 1 means a dimension or tracking-scale/coordinate-validity check failed, and 2 means the recording could not be checked completely. Only geometry present in the recording is checked. Orbit radii, model interaction lengths, speed, detection visuals, and the boundary handle are outside this geometry check. Hand alignment and physical grab reach still require headset observation for point 2 of the physical-layout feature check.

## Control built-in scenarios over OSC

Send `/scenario/param <name> <value>` to change a parameter on the **currently active scenario**. Send the name as a string and the value as a number. Names are case-insensitive. Select the scenario first in the Researcher Panel or with `/scenario/load <id>`.

| Scenario | Parameter | Range and effect |
| --- | --- | --- |
| 0 · External OSC | — | The external controller owns its simulation parameters. |
| 1 · Crowd Avoidance | `speed` | 0.1–3 m/s cruise speed |
| | `personalSpace` | 0.2–2.5 m user repulsion radius |
| | `repulsion` | 0–10 user repulsion strength |
| | `agentCount` | 4–120 agents. Changing it rebuilds the crowd. |
| 2 · Swarmalators | `J` | −1.5 to 1.5 phase-dependent spatial coupling |
| | `K` | −1.5 to 1.5 phase coupling |
| | `speed` | 0.1–4× motion speed |
| | `preset` | 0 Sync, 1 Async, 2 Phase Wave, 3 Splinter, 4 Active Wave |
| 3 · Attractors & Repellers | `speed` | 0.2–5 rad/s base angular speed |
| 4 · Musical Encounters | `speed` | 0.1–3 m/s base sphere speed |
| | `agentCount` | 0–120 autonomous spheres. Default 5. Changes live. |
| 5 · Self-Assembly | `tempo` | 0.2–2.5 Hz base musical tempo |
| | `maxSize` | 2–18 cubes per structure |

To run Musical Encounters with 12 autonomous spheres, send these OSC messages in order:

```text
/scenario/load 4
/scenario/param "agentCount" 12
```

The count is rounded to a whole number and clamped to 0–120. Increasing it adds simulated spheres at the current arena location. Decreasing it removes the last sphere IDs first. The remaining spheres, the two cubes (IDs 5 and 6), and the arena keep their current state. Count 0 leaves a cube-only setup. The selected count is retained on reset or when returning to the scenario during the same app run.

Speed parameters and presets immediately rescale existing velocities. Calibration reference changes leave active scenario positions, dimensions, velocities, and audio unchanged.
