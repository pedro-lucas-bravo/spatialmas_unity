# Hand joint capture, streaming and replay

This prototype supplements the regular SpatialMAS session. For the experiment workflow see [Session → Hand joints](USER_GUIDE_RESEARCHERS.md#hand-joints). For OSC argument offsets, controls and a Python decoder see [Optional hand joints](OSC_API_SPECIFICATION.md#optional-hand-joints-v1).

## Choosing data for a study

**Record** controls inclusion in the normal session. **Stream OSC** can run separately. Both start off, remain set across scenario switches and can be changed from the researcher panel or the OSC router. Record locks from start through stop, including sessions started remotely. Leave it checked for repeated sessions or clear it before the next one. **Show skeleton** affects local researchers only. It can preview on its own. Participant Mode suppresses the skeleton and researcher status while leaving the input and output settings intact.

The application maintains one OSC destination. A registered endpoint and an active stream describe attempted sends. Confirm reception, packet loss and clock alignment in the receiver. UDP and the recording download server are unencrypted. Use an isolated trusted network and include motion data in the study's consent and handling procedures.

## Measurement path

1. `HandJointSession` binds to a running XR Hands subsystem. It accepts one Dynamic callback per Unity frame, skips BeforeRender, and checks the joint update flag for each hand. Valid joint poses can be present even without the separate hand-root update. It reads the tracking-space observations directly, excluding the interaction pointer, rendered bones and grab filter.
2. `HandSourceFeature` reads Unity's existing source node on the same OpenXR locate call. A successful active hand and an active source node are both required. Controller-derived poses are excluded. Unsupported or inactive source information is **Unknown**. A runtime can supply usable joints without disclosing their origin. Exclude Unknown when the protocol requires confirmed optical measurements. See [OpenXR source state](https://registry.khronos.org/OpenXR/specs/1.1/man/html/XrHandTrackingDataSourceStateEXT.html).
3. `HandScaleFeature` requests `XR_FB_hand_tracking_mesh` as an optional extension on Standalone and Android. It adds [XrHandTrackingScaleFB](https://registry.khronos.org/OpenXR/specs/1.1/man/html/XrHandTrackingScaleFB.html) to the existing locate output chain with `overrideHandScale = 0`. Sensor and current output are the runtime's estimated and effective scale factors. Only a fresh, finite, positive pair is accepted. SpatialMAS preserves both values in the optional joint CSV and OSC packets without applying either factor to the hand model, tracking, participant scale or calibration reference. An absent pair stays absent even if hand tracking works. Check runtime availability separately on Link and on device.
4. `XRInteractionRigSetup.TrackingPoseToWorld` applies the camera offset exactly once. `EmbodimentTelemetrySampler` supplies the same tracking frame revision as body/object recording. The calibration marker is independent. To compare with a physical reference, transform the world pose offline and check changes in both revisions.
5. A tracked joint can be an estimate. A valid bit means the application accepted a usable pose. Fidelity represents the runtime's [HighFidelityPose flag](https://docs.unity3d.com/Packages/com.unity.xr.hands@1.9/api/UnityEngine.XR.Hands.XRHandJointTrackingState.html) when supplied. A missing bit does not distinguish inferred from unspecified. Joint radius is an estimated landmark radius, independent of pose validity. Validate any use of these signals as physical measurements against the study's reference.

## Session schema

The regular metadata stays at version 2. With Record selected the file inventory adds `xr_hand_joints.csv`, `handJointSchemaVersion` is 1 and `handJointSampling` describes the independent clocked stream. The CSV is UTF-8 with an invariant decimal point. It has **439 columns** in one row per paired observation.

| Columns, starting at 1 | Order and meaning |
| --- | --- |
| 1–9 | `TimestampISO` (UTC), `ElapsedMs`, `SampleId`, `Frame`, `SessionId`, `SchemaVersion`, `TrackingRevision`, `CalibrationRevision`, `CoordinatesValid` |
| 10–16 then 17–23 | `L_` then `R_`, each followed by `source` (Optical, Controller, Unknown), `updated` (0/1), `valid_mask`, `fidelity_mask`, `radius_mask`, `hand_scale_sensor`, `hand_scale_current` |
| 24–231 then 232–439 | Left, then right. For each of the 26 IDs below use `{L or R}_{name}_` followed by `x_m,y_m,z_m,qx,qy,qz,qw,radius_m` in that order. XYZ in Unity world metres, quaternion XYZW, radius in metres. |

| OpenXR IDs | Unity landmarks in file and wire order |
| --- | --- |
| 0, 1 | Palm, Wrist |
| 2–5 | ThumbMetacarpal, ThumbProximal, ThumbDistal, ThumbTip |
| 6–10 | IndexMetacarpal, IndexProximal, IndexIntermediate, IndexDistal, IndexTip |
| 11–15 | MiddleMetacarpal, MiddleProximal, MiddleIntermediate, MiddleDistal, MiddleTip |
| 16–20 | RingMetacarpal, RingProximal, RingIntermediate, RingDistal, RingTip |
| 21–25 | LittleMetacarpal, LittleProximal, LittleIntermediate, LittleDistal, LittleTip |

For each decimal mask, bit `1 << j` refers to OpenXR ID `j`. Unity enumerates wrist before palm and aliases its first entry. Use `HandJointSide.UnityJoint` for conversion. Blank CSV cells indicate unavailable values. For example, read `R_IndexTip_x_m` only with bit 10 of `R_valid_mask` set. The OSC counterpart has the same order and masks with millimetres and zero placeholders.

### Timing and gaps

- These are application observations. The actual sensor exposure time and the amount of runtime prediction are unknown. Count valid fresh updates using timestamps. Ignore missing callbacks when estimating the rate of measurements. The live display counts callbacks with at least one valid pose per hand over a recent window of about a second.
- Each Dynamic callback represents both sides, including partial or total loss. When callbacks disappear, the running application emits empty markers at approximately 100 ms intervals, frame permitting. A suspended application cannot emit markers. Check elapsed time jumps as well as masks.
- A gap episode begins on an incomplete hand or a break longer than 100 ms. The loss warning requires roughly half a second with zero valid poses. A single missing fingertip is partial even when other digits remain available.
- `SampleId` is an independent observation sequence shared by the two outgoing joint packets and the associated CSV row. It need not start at 1 in a session. Packet selection targets 25 Hz from current observations without replaying old samples. Use `SessionId` plus joint `SampleId` to check UDP against CSV. Convert elapsed microseconds to milliseconds before comparing.
- To align to body/object rows use `SessionId` and the **nearest valid ElapsedMs** within an explicitly chosen tolerance. Inspect the offset and never interpolate across loss or tracking changes. Body and object rows share their own IDs with each other. Their 50 Hz default target does not control joint capture. External equipment needs a separately validated time mapping.

### Storage and display

The recorder copies observations into a bounded 128-frame queue. A dedicated writer formats invariant values and drains on the recorder's flush or stop. Slow storage can stall the producer when the queue fills. At 50 observations/s, 52 × 8 float32 values alone represent about 300 MB/hour before text conversion, masks and metadata. Measure actual file growth and frame timing on the target device. The URL listing and completed-session ZIP include the optional file. Individual transfers read a fixed length in chunks. Keep enough free space and stop recording before downloading a complete session.

`HandSkeletonOverlay` draws a single stereo mesh with no colliders or interactors. Adjust the **Researcher Hand Skeleton** colours and marker/bone radii in the active SpatialMASConfig asset. These are display dimensions. Invalid points and any bone missing either endpoint disappear. Red indicates recording, cyan indicates OSC, red joints with cyan bones show both. Dim colours indicate armed or waiting states.

Replay indexes the selected local CSV asynchronously. It uses stored world coordinates directly without applying the current marker or camera offset. It shows exact samples, pauses on scrub/step, and hides both sides inside a tracking-frame change or an interval longer than 100 ms. Incomplete hands mark the corresponding timeline lane. The playhead is relative to the first observation. A new application launch may place world zero elsewhere in a physical room. Replay is visual only. Existing live streams continue to reflect the wearer's hands. Replay blocks recording while loading, playing and paused, and recording blocks replay.

### Why the original translucent hand model was retained

In a Quest 3 comparison through Link on 16 December 2026, the wearer preferred the original translucent hands. The experimental fit adjusted the mesh around all 26 joint centres per hand using the effective scale. Both hands received the adjustment and the joint centres stayed fixed. The wearer still saw discrepancies between the skeleton and physical fingers. Alignment appeared better with the back of the hand facing the headset, including in the Quest system view. We removed the experimental renderer and its switch. **Show skeleton** remains available independently.

Six local recordings contained 5,812 paired rows and 11,133 optical hand observations with scale data. The effective scale ranged from 0.940 to 1.167. For each observation, summing the three segment lengths from index proximal joint to fingertip and dividing by the effective scale gave 84.62 mm, matching the model's reference length. The runtime had already scaled the joint positions. **Do not multiply recorded coordinates by hand scale again.** In a calculation on those observations, scaling the wrist-to-index-tip vector a second time would have displaced the tip by a median of 7.9 mm from its reported position.

These figures describe the tracking model. They do not measure anatomical error. A count of 26/26 indicates pose availability, and visible alignment also depends on the mesh and viewing conditions. The Link comparison did not establish the cause of the discrepancies or test the fit on standalone Quest. For precision studies, validate against an independent physical reference across the hand orientations and motions used in the task.

## Verification

1. Run Unity EditMode tests for `HandJointSessionTests`, `HandJointReplayTests`, `HandSourceFeatureTests` and `HandScaleFeatureTests`. Run PlayMode tests for `WorldPanelInteractionTests`, `WifiLogExportServerTests` and `QuestHandInteractionTests`. Keep the legacy six-file and existing OSC checks enabled.
2. On desktop without a provider, run an opted-in recording. Confirm missing fields and lost status. Load a headset session and exercise both endpoints of the timeline, single stepping, all four speeds and mutual exclusion.
3. Repeat on Link and native Quest independently. Verify ordinary hands with both switches off, preview alone, each output alone, both outputs, and Participant Mode. Check alignment in each eye, near and distant grabs and UI selection. Lose one hand, occlude fingers, remove both hands and reacquire. Test controllers and document reported source. Report scale and radius availability separately for each side. Leave unsupported values blank.
4. Exercise the OSC decoder and `get` before and after a panel change. Verify locked Record rejects changes, delayed connection starts an armed stream, and changing scenarios preserves choices. Check OSC/CSV pairing, missing-data masks, measured cadence, CPU/frame-time impact, queue backpressure, rapid restart and a long export.
5. Load the finished recording in both runtimes. Verify left cyan, right violet, independent amber gap lanes, hidden geometry at gaps and correct original alignment. Confirm scrubbing through objects never grabs or generates replay input. Test a tracking-origin change and compare the stored coordinates to body/object data at matching times.
