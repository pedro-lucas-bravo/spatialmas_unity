using System;
using SpatialMAS.Core;
using SpatialMAS.Scenarios;
using UnityEngine;

namespace SpatialMAS.UI
{
    /// <summary>Panel state and requested settings for the next scenario load, in Unity world metres.</summary>
    public readonly struct ResearcherView : IEquatable<ResearcherView>
    {
        public readonly bool Headset, Panel, Participant, Pinned, Paused, AgentIds, Skeleton, Diagnostics;
        public readonly int Tab, Scenario, Mode, Layout;
        public readonly Vector3 Center;

        public ResearcherView(bool headset, bool panel, bool participant, bool pinned, bool paused,
            bool agentIds, bool skeleton, bool diagnostics, int tab, int scenario, int mode, int layout, Vector3 center)
        {
            Headset = headset;
            Panel = panel;
            Participant = participant;
            Pinned = pinned;
            Paused = paused;
            AgentIds = agentIds;
            Skeleton = skeleton;
            Diagnostics = diagnostics;
            Tab = tab;
            Scenario = scenario;
            Mode = mode;
            Layout = layout;
            Center = center;
        }

        public bool Equals(ResearcherView other) =>
            Headset == other.Headset && Panel == other.Panel && Participant == other.Participant &&
            Pinned == other.Pinned && Paused == other.Paused && AgentIds == other.AgentIds &&
            Skeleton == other.Skeleton && Diagnostics == other.Diagnostics && Tab == other.Tab &&
            Scenario == other.Scenario && Mode == other.Mode && Layout == other.Layout && Center.Equals(other.Center);

        public override bool Equals(object obj) => obj is ResearcherView view && Equals(view);
        public override int GetHashCode() => HashCode.Combine(
            HashCode.Combine(Headset, Panel, Participant, Pinned, Paused, AgentIds, Skeleton, Diagnostics),
            Tab, Scenario, Mode, Layout, Center);
    }

    public partial class SpatialResearcherHUD
    {
        internal CrowdPack ActivePack => _scenarioManager?.ActivePack;

        internal string LaunchPack(CrowdPack pack)
        {
            if (_scenarioManager == null) return "Scenario manager unavailable.";
            if (_recorder?.IsRecording == true || _joints?.IsRecording == true)
                return "Stop recording before launching a pack.";
            if (_recorder?.HandReplayActive == true || ReplayActive)
                return "Close hand replay before launching a pack.";
            SetClearConfirmation(false);
            _confirmedTarget = _pendingPresetToApply = -1;
            _pendingResetScenario = false;
            _scenarioManager.LoadPack(pack);
            _nextPanelStatusRefresh = 0f;
            return null;
        }

        public ResearcherView ReadResearcherView()
        {
            bool headset = IsHeadsetActive;
            bool participant = _panelLifecycle != null && !_panelLifecycle.ResearcherMode;
            bool panel = headset ? _panelLifecycle != null && _panelLifecycle.Visible :
                _showScreenOverlayOnDesktop || _confirmationTarget != -1;

            // Skeleton and diagnostics are preferences. Participant Mode suppresses researcher visuals
            // without changing those preferences or the independent stream and recorder settings.
            return new ResearcherView(headset, panel && !participant, participant,
                _panelFollow != null && _panelFollow.Pinned,
                _scenarioManager != null && _scenarioManager.IsPaused,
                _agentManager != null && _agentManager.ShowAgentIds,
                _joints != null && _joints.ShowSkeleton,
                _diagnostics != null && _diagnostics.activeSelf,
                _selectedTab, _scenarioManager != null ? _scenarioManager.ActiveScenarioId : 0,
                _modeSwitcher != null ? (int)_modeSwitcher.CurrentMode : 0,
                _scenarioManager != null ? (int)_scenarioManager.NextLayout : 0,
                _scenarioManager != null ? _scenarioManager.NextScenarioCenter : Vector3.zero);
        }

        // F8 and the left controller chord use this same path after recovering access.
        private void OnPanelVisibilityChanged(bool visible)
        {
            if (!visible) return;
            SyncHandVisibility();
            if (!IsHeadsetActive) RevealDesktopPanel();
        }

        private void RevealDesktopPanel()
        {
            _showScreenOverlayOnDesktop = true;
            if (_desktopRig != null && _desktopRig.IsFpsCursorLocked) _desktopRig.SetFpsCursorLock(false);
        }

        /// <summary>Apply one validated request on Unity's main thread. Null means success.</summary>
        public string ApplyResearcherControl(string key, int value)
        {
            bool action = key == "recall" || key == "reset" || key == "clear" ||
                key == "centerAhead" || key == "referenceAhead" || key == "referenceReset";
            if (action && value != 1) return "This action requires 1.";
            if (value < 0 || value > (key == "tab" ? 2 : 1)) return "Invalid researcher control value.";
            if (_panelLifecycle == null) return "Researcher panel unavailable.";

            Vector3 ahead = default;
            if (key == "centerAhead" || key == "referenceAhead")
            {
                if (IsHeadsetActive)
                {
                    if (!TryGetWorldHeadPose(out Pose tracked)) return "Head tracking unavailable.";
                    ahead = PointAheadOf(tracked);
                }
                else
                {
                    if (Camera.main == null) return "Desktop camera unavailable.";
                    ahead = PositionAhead();
                }
            }

            bool enabled = value == 1;
            switch (key)
            {
                case "panel":
                    if (enabled && !_panelLifecycle.ResearcherMode) return "Exit Participant Mode to show the panel.";
                    ResearcherView current = ReadResearcherView();
                    if (current.Panel == enabled) return null;
                    if (current.Headset)
                    {
                        if (enabled) _panelLifecycle.Show();
                        else _panelLifecycle.Hide();
                    }
                    else if (enabled) RevealDesktopPanel();
                    else
                    {
                        CancelPendingPanelActions();
                        _showScreenOverlayOnDesktop = false;
                    }
                    break;
                case "participant":
                    if (enabled == !_panelLifecycle.ResearcherMode) return null;
                    if (enabled) _panelLifecycle.ResearcherMode = false;
                    else _panelLifecycle.RecoverResearcherAccess();
                    break;
                case "recall":
                    if (!_panelLifecycle.ResearcherMode) return "Exit Participant Mode to recall the panel.";
                    CancelPendingPanelActions();
                    _panelLifecycle.Recall();
                    break;
                case "tab":
                    if (_tabPages[value] == null) return "Panel tabs unavailable.";
                    _pendingDesktopTab = _confirmedTarget = -1;
                    SelectPanelTab(value);
                    _desktopHudScroll = Vector2.zero;
                    break;
                case "pinned":
                    if (_panelFollow == null || !IsHeadsetActive) return "Pinning requires a headset.";
                    if (_panelFollow.Pinned == enabled) return null;
                    if (!TryGetWorldHeadPose(out Pose head)) return "Head tracking unavailable.";
                    SetPanelPinned(enabled, head);
                    break;
                case "paused":
                    if (_scenarioManager == null) return "Scenario manager unavailable.";
                    _pendingTogglePause = false;
                    if (_scenarioManager.IsPaused != enabled) _scenarioManager.SetPaused(enabled);
                    break;
                case "agentIds":
                    if (_agentManager == null || _bus == null) return "Agent labels unavailable.";
                    _pendingToggleAgentIds = false;
                    if (_agentManager.ShowAgentIds != enabled) _bus.SetShowAgentIds(enabled);
                    break;
                case "skeleton":
                    if (_joints == null) return "Hand joints unavailable.";
                    _joints.ShowSkeleton = enabled;
                    break;
                case "diagnostics":
                    if (_diagnostics == null || _diagnosticsButton == null) return "Diagnostics unavailable.";
                    if (enabled && _showReplay) return "Close hand replay to show diagnostics.";
                    SetDiagnosticsVisible(enabled);
                    break;
                case "mode":
                    if (_modeSwitcher == null || _bus == null) return "Display mode unavailable.";
                    _pendingToggleDisplayMode = false;
                    if ((int)_modeSwitcher.CurrentMode != value) _bus.SetXRDisplayMode((XRDisplayMode)value);
                    break;
                case "reset":
                case "clear":
                    if (_scenarioManager == null) return "Scenario manager unavailable.";
                    if (_recorder?.IsRecording == true || _joints?.IsRecording == true)
                        return "Stop recording before resetting or clearing the scenario.";
                    SetClearConfirmation(false);
                    _confirmedTarget = _pendingPresetToApply = -1;
                    _pendingResetScenario = false;
                    if (key == "reset") _scenarioManager.ResetActiveScenario();
                    else _scenarioManager.ClearAll("osc");
                    break;
                case "centerAhead":
                    if (_bus == null || _scenarioManager == null) return "Scenario placement unavailable.";
                    _pendingSetScenarioCenter = false;
                    _bus.SetScenarioCenter(ahead);
                    break;
                case "referenceAhead":
                case "referenceReset":
                    if (_bus == null || _calibration == null) return "Calibration reference unavailable.";
                    if (_calibration.Locked) return "Unlock the calibration reference first.";
                    _pendingPlaceReference = _pendingResetReference = _pendingResetReferenceRotation = false;
                    _pendingReferenceDegrees = 0;
                    if (key == "referenceReset") _bus.SetCalibrationPose(Vector3.zero, Quaternion.identity);
                    else _bus.SetCalibrationPose(ahead, _calibration.Snapshot.Rotation);
                    break;
                default:
                    return "Unknown researcher control.";
            }
            _nextPanelStatusRefresh = 0f;
            return null;
        }
    }
}
