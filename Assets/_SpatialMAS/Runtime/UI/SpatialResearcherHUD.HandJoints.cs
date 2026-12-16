using System;
using SpatialMAS.XR;
using TMPro;
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.UI;

namespace SpatialMAS.UI
{
    public partial class SpatialResearcherHUD
    {
        private static readonly float[] ReplaySpeeds = { .25f, .5f, 1f, 2f };
        private static readonly string[] SpeedLabels = { "0.25×", "0.5×", "1×", "2×" };
        private static readonly Color32 LeftTrack = new(67, 223, 245, 255);
        private static readonly Color32 RightTrack = new(179, 139, 255, 255);
        private static readonly Color32 GapMark = new(255, 181, 52, 255);

        private HandJointSession _joints;
        private Action _pendingHandActions;
        private GameObject _handSection, _liveControls, _replayControls, _transport;
        private Button _sessionRecordButton, _replayButton;
        private Toggle _jointRecord, _jointStream, _jointPreview;
        private TextMeshProUGUI _handTitle, _handStatus, _jointHint, _leftQuality, _rightQuality;
        private GameObject _handIndicator;
        private RawImage _palm, _recordMark, _streamMark;
        private readonly Texture2D[] _iconMasks = new Texture2D[3];

        // Shared supersampled masks, independent of the font's glyph coverage.
        private void BuildHandIcon(Transform parent)
        {
            RawImage Layer(int index, string name, Func<float, float, bool> inside)
            {
                var mask = new Texture2D(160, 120, TextureFormat.RGBA32, true)
                    { name = name, wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Trilinear };
                var pixels = new Color32[mask.width * mask.height];
                for (int i = 0; i < pixels.Length; i++)
                {
                    float x = (i % mask.width + .5f) / 4f;
                    float y = (i / mask.width + .5f) / 4f;
                    pixels[i] = new Color32(255, 255, 255, inside(x, y) ? (byte)255 : (byte)0);
                }
                mask.SetPixels32(pixels);
                mask.Apply(true, true);
                _iconMasks[index] = mask;
                var image = new GameObject(name, typeof(RectTransform), typeof(RawImage)).GetComponent<RawImage>();
                image.transform.SetParent(parent, false);
                SetTopLeftRect(image.rectTransform, new Rect(563, 97, 40, 30));
                image.material = Resources.Load<Material>("Mat_SpatialMAS_WorldUI");
                image.texture = mask;
                image.raycastTarget = false;
                image.enabled = false;
                return image;
            }

            _palm = Layer(0, "Hand output", (x, y) =>
            {
                bool Finger(float center, float tip) =>
                    new Vector2(x - center, y - Mathf.Clamp(y, 12, tip)).sqrMagnitude <= 3.24f;
                float thumb = Mathf.Clamp((x - y + 14) * .5f, 0, 8);
                return Finger(9, 24) || Finger(14.5f, 27) || Finger(20, 25) || Finger(25.5f, 21)
                    || new Vector2(x - 17.25f, Mathf.Min(y - 11.5f, 0)).sqrMagnitude <= 101 && y <= 14
                    || new Vector2(x - 3 - thumb, y - 17 + thumb).sqrMagnitude <= 5;
            });
            _recordMark = Layer(1, "Hand recording", (x, y) => new Vector2(x - 34, y - 6).sqrMagnitude <= 21);
            _streamMark = Layer(2, "Hand streaming", (x, y) =>
            {
                float r = new Vector2(x - 26, y - 16).magnitude;
                return x >= 29 && y >= 17 && (Mathf.Abs(r - 6) <= 1.25f || Mathf.Abs(r - 11.5f) <= 1.25f);
            });
        }

        private void SyncHandIcon(bool researcher)
        {
            if (_palm == null) return;
            bool record = researcher && _joints != null && _joints.RecordingJoints;
            bool stream = researcher && _joints != null && _joints.Streaming;
            _palm.enabled = record || stream;
            _recordMark.enabled = record;
            _streamMark.enabled = stream;
            if (!_palm.enabled) return;
            _recordMark.color = _joints.RecordColor;
            _streamMark.color = _joints.StreamColor;
            _palm.color = stream ? _streamMark.color : _recordMark.color;
        }

        private void DrawDesktopHandIcon()
        {
            var rect = GUILayoutUtility.GetRect(32, 24, GUILayout.ExpandWidth(false));
            if (_palm == null || !_palm.enabled || Event.current.type != EventType.Repaint) return;
            var previous = GUI.color;
            void Draw(RawImage layer)
            {
                if (!layer.enabled) return;
                GUI.color = layer.color;
                GUI.DrawTexture(rect, layer.texture);
            }
            Draw(_palm);
            Draw(_recordMark);
            Draw(_streamMark);
            GUI.color = previous;
        }
        private TextMeshProUGUI _indicatorLabel;
        private bool _showReplay;
        private Button _previousLog, _nextLog, _loadLog, _refreshLogs;
        private TextMeshProUGUI _replayName, _replayStatus, _replayTime, _playLabel;
        private Slider _scrub;
        private RawImage _timeline;
        private Texture2D _gapTexture;
        private readonly GameObject[] _speedMarkers = new GameObject[ReplaySpeeds.Length];

        private HandJointReplay Replay => _joints != null ? _joints.Replay : null;
        private bool ReplayActive => Replay?.Active == true;
        private bool ReplayReady => ReplayActive && !Replay.Loading && Replay.Count > 0;
        private bool ShowHandStatus => _joints != null && (_joints.RecordEnabled || _joints.StreamEnabled);
        private string HandStatus
        {
            get
            {
                string rec = _joints.RecordingJoints ? "active" : _joints.RecordEnabled ? "armed" : "off";
                string osc = !_joints.StreamEnabled ? "off" : !_joints.HasDestination ? "waiting for destination" :
                    _joints.Streaming ? "active" : "waiting for data";
                return $"REC {rec}    ·    OSC {osc}";
            }
        }

        private string JointHint => _joints.IsRecording
            ? "Record is locked until this session stops."
            : "Record adds joints to the next session. Stream OSC runs live.";

        private string ReplayTime => $"{Replay.PositionMs / 1000:F2} / {Replay.DurationMs / 1000:F2} s" +
            $"    ·    Sample {Replay.Index + 1} / {Replay.Count}";

        public void BindHandJoints(HandJointSession joints)
        {
            _joints = joints;
            _pendingHandActions = null;
            _showReplay = ReplayActive;
            SyncHandVisibility();
            _nextPanelStatusRefresh = 0f;
            UpdateWorldCanvasText();
        }

        private void SyncHandVisibility()
        {
            bool researcher = _panelLifecycle?.ResearcherMode != false;
            SyncHandIcon(researcher);
            if (_joints != null && _joints.ResearcherVisible != researcher)
                _joints.ResearcherVisible = researcher;
            if (!researcher && _handIndicator != null) _handIndicator.SetActive(false);
        }

        // The two panels use the same session state. Even a load, seek or visibility change
        // requested from IMGUI runs outside OnGUI and can be cancelled by Participant Mode.
        private void ProcessHandControls()
        {
            SyncHandVisibility();
            var actions = _pendingHandActions;
            _pendingHandActions = null;
            if (actions != null && _panelLifecycle?.ResearcherMode != false)
            {
                actions();
                _nextPanelStatusRefresh = 0f;
            }

            if (_joints != null && _jointRecord.interactable == _joints.IsRecording)
                _nextPanelStatusRefresh = 0f;
            if (_showReplay && _joints != null && _joints.IsRecording && !ReplayActive)
                _showReplay = false;
            if (ReplayReady)
            {
                if (_gapTexture == null) BuildGapTexture();
                _scrub.SetValueWithoutNotify(Replay.Progress);
            }
            else if (_gapTexture != null)
            {
                _timeline.texture = null;
                Destroy(_gapTexture);
                _gapTexture = null;
            }
            UpdateHandIndicator();
        }

        private void SetJointRecord(bool value)
        {
            if (!_joints.IsRecording) _joints.RecordEnabled = value;
        }

        private void ToggleReplayView()
        {
            if (_showReplay)
            {
                Replay.Close();
                _showReplay = false;
            }
            else if (!_joints.IsRecording)
            {
                Replay.Refresh();
                _showReplay = true;
                SetDiagnosticsVisible(false);
            }
        }

        private void LoadSelection()
        {
            if (!_joints.IsRecording && !ReplayActive && Replay.HasSelection) Replay.Load();
        }

        private void BuildHandControls(Transform page)
        {
            _handSection = CreatePanelGroup(page, "Hand joints");
            var section = _handSection.transform;
            _handTitle = CreatePanelLabel(section, "Hand joints", new Rect(18, 338, 330, 45), 22, p => p.primaryText);
            _replayButton = CreateWorldButton(section, "Replay saved session", new Rect(354, 338, 248, 45),
                () => _pendingHandActions += ToggleReplayView);
            _handStatus = CreatePanelLabel(section, "", new Rect(18, 389, 584, 28), 19, p => p.accent);
            _liveControls = CreatePanelGroup(section, "Live");
            var live = _liveControls.transform;
            _jointRecord = CreateCheckbox(live, "Record", 18, 145, value => _pendingHandActions += () => SetJointRecord(value));
            _jointStream = CreateCheckbox(live, "Stream OSC", 171, 191, value => _pendingHandActions += () => _joints.StreamEnabled = value);
            _jointPreview = CreateCheckbox(live, "Show skeleton", 370, 232, value => _pendingHandActions += () => _joints.ShowSkeleton = value);
            _jointHint = CreatePanelLabel(live, "", new Rect(18, 477, 584, 24), 18, p => p.secondaryText);
            _leftQuality = CreatePanelLabel(live, "", new Rect(18, 513, 584, 32), 20, p => p.primaryText);
            _rightQuality = CreatePanelLabel(live, "", new Rect(18, 548, 584, 32), 20, p => p.primaryText);
            BuildReplayControls(section);
            _handSection.SetActive(false);
        }

        private Toggle CreateCheckbox(Transform parent, string name, float x, float width, UnityAction<bool> changed)
        {
            var bounds = new Rect(x, 425, width, 48);
            var surface = CreatePanelImage(parent, name, bounds, p => p.button, true);
            var toggle = surface.gameObject.AddComponent<Toggle>();
            toggle.targetGraphic = surface;
            StylePanelControl(toggle, surface, bounds);
            CreatePanelImage(surface.transform, "Border", new Rect(13, 12, 24, 24), p => p.secondaryText);
            CreatePanelImage(surface.transform, "Box", new Rect(15, 14, 20, 20), p => p.inset);
            toggle.toggleTransition = Toggle.ToggleTransition.None;
            toggle.graphic = CreatePanelImage(surface.transform, "Checked", new Rect(18, 17, 14, 14), p => p.selectionMarker);
            CreatePanelLabel(surface.transform, name, new Rect(46, 0, width - 48, 48), 19, p => p.primaryText);
            toggle.SetIsOnWithoutNotify(false);
            toggle.onValueChanged.AddListener(changed);
            return toggle;
        }

        private void BuildReplayControls(Transform section)
        {
            _replayControls = CreatePanelGroup(section, "Replay");
            var page = _replayControls.transform;
            _replayName = CreatePanelLabel(page, "", new Rect(18, 422, 584, 30), 20, p => p.primaryText);
            _replayName.richText = false;
            _previousLog = CreateWorldButton(page, "Previous", new Rect(18, 459, 140, 45),
                () => _pendingHandActions += () => Replay.Select(-1));
            _nextLog = CreateWorldButton(page, "Next", new Rect(166, 459, 140, 45),
                () => _pendingHandActions += () => Replay.Select(1));
            _refreshLogs = CreateWorldButton(page, "Refresh", new Rect(314, 459, 140, 45),
                () => _pendingHandActions += () => Replay.Refresh());
            _loadLog = CreateWorldButton(page, "Load", new Rect(462, 459, 140, 45),
                () => _pendingHandActions += LoadSelection);
            _replayStatus = CreatePanelLabel(page, "", new Rect(18, 508, 584, 48), 18, p => p.secondaryText);
            _replayStatus.richText = false;
            _transport = CreatePanelGroup(page, "Playback");
            var controls = _transport.transform;
            _replayTime = CreatePanelLabel(controls, "", new Rect(18, 559, 584, 27), 18, p => p.primaryText);
            CreatePanelLabel(controls, "L", new Rect(18, 593, 24, 24), 18, p => LeftTrack);
            CreatePanelLabel(controls, "R", new Rect(18, 619, 24, 24), 18, p => RightTrack);
            var track = new GameObject("Scrub", typeof(RectTransform), typeof(RawImage), typeof(Slider));
            track.transform.SetParent(controls, false);
            _timeline = track.GetComponent<RawImage>();
            _timeline.material = Resources.Load<Material>("Mat_SpatialMAS_WorldUI");
            SetTopLeftRect(_timeline.rectTransform, new Rect(46, 594, 552, 48));
            _scrub = track.GetComponent<Slider>();
            var cursor = CreatePanelImage(track.transform, "Playhead", new Rect(0, 0, 6, 4), p => Color.white);
            cursor.rectTransform.pivot = new Vector2(.5f, .5f);
            _scrub.targetGraphic = cursor;
            _scrub.handleRect = cursor.rectTransform;
            _scrub.onValueChanged.AddListener(t => _pendingHandActions += () => Replay.Seek(t));
            CreateWorldButton(controls, "Step back", new Rect(18, 653, 188, 46),
                () => _pendingHandActions += () => Replay.Step(-1));
            _playLabel = CreateWorldButton(controls, "Play", new Rect(216, 653, 188, 46),
                () => _pendingHandActions += () => Replay.TogglePlay()).GetComponentInChildren<TextMeshProUGUI>();
            CreateWorldButton(controls, "Step forward", new Rect(414, 653, 188, 46),
                () => _pendingHandActions += () => Replay.Step(1));
            for (int i = 0; i < ReplaySpeeds.Length; i++)
            {
                float speed = ReplaySpeeds[i];
                var button = CreateWorldButton(controls, SpeedLabels[i], new Rect(18 + i * 148, 706, 140, 44),
                    () => _pendingHandActions += () => Replay.Speed = speed);
                _speedMarkers[i] = CreateSelectionMark(button).gameObject;
            }
            CreatePanelLabel(controls, "Drag to seek    ·    Amber marks tracking gaps",
                new Rect(18, 757, 584, 29), 18, p => p.secondaryText);
        }

        private void RefreshHandControls()
        {
            _handSection.SetActive(_joints != null);
            if (_joints == null) return;
            _liveControls.SetActive(!_showReplay);
            _replayControls.SetActive(_showReplay);
            _diagnosticsButton.gameObject.SetActive(!_showReplay);
            _handTitle.text = _showReplay ? "Hand joint replay" : "Hand joints";
            _replayButton.interactable = !_joints.IsRecording && Replay != null;
            _replayButton.GetComponentInChildren<TextMeshProUGUI>(true).text = _showReplay ? "Exit replay" : "Replay saved session";
            _handStatus.text = (_showReplay ? "Live inputs    " : "") + HandStatus;
            _handStatus.color = _joints.StreamEnabled && !_joints.HasDestination ? _panelPalette.pending : _panelPalette.accent;
            if (_indicatorLabel != null) _indicatorLabel.text = "Hand joints    " + HandStatus;
            if (!_showReplay)
            {
                _jointRecord.interactable = !_joints.IsRecording;
                _jointRecord.SetIsOnWithoutNotify(_joints.RecordEnabled);
                _jointStream.SetIsOnWithoutNotify(_joints.StreamEnabled);
                _jointPreview.SetIsOnWithoutNotify(_joints.ShowSkeleton);
                _jointRecord.GetComponentInChildren<TextMeshProUGUI>(true).color =
                    _joints.IsRecording ? _panelPalette.secondaryText : _panelPalette.primaryText;
                _jointHint.text = JointHint;
                _leftQuality.text = _joints.LeftQuality;
                _rightQuality.text = _joints.RightQuality;
                _leftQuality.color = _joints.LeftWarning ? _panelPalette.pending : _panelPalette.primaryText;
                _rightQuality.color = _joints.RightWarning ? _panelPalette.pending : _panelPalette.primaryText;
                return;
            }

            _replayName.text = Replay.HasSelection ? Replay.SelectedName : "Saved sessions";
            _replayStatus.text = Replay.Status;
            _previousLog.interactable = _nextLog.interactable = _loadLog.interactable = !ReplayActive && Replay.HasSelection;
            _refreshLogs.interactable = !ReplayActive;
            _transport.SetActive(ReplayReady);
            if (!ReplayReady) return;
            _playLabel.text = Replay.Playing ? "Pause" : "Play";
            _replayTime.text = ReplayTime;
            for (int i = 0; i < ReplaySpeeds.Length; i++)
                _speedMarkers[i].SetActive(ReplaySpeeds[i] == Replay.Speed);
        }

        // A single cached image serves both panels. Each bin checks the full interval,
        // including gaps shorter than one pixel. Unity texture row zero is the bottom.
        private void BuildGapTexture()
        {
            const int bins = 320, rows = 9;
            var pixels = new Color32[bins * rows];
            for (int x = 0; x < bins; x++)
            {
                float from = (float)x / bins, to = (float)(x + 1) / bins;
                Color32 left = Replay.HasGap(true, from, to) ? GapMark : LeftTrack;
                Color32 right = Replay.HasGap(false, from, to) ? GapMark : RightTrack;
                for (int y = 0; y < 4; y++)
                {
                    pixels[x + y * bins] = right;
                    pixels[x + (y + 5) * bins] = left;
                }
            }
            _gapTexture = new Texture2D(bins, rows, TextureFormat.RGBA32, false)
                { filterMode = FilterMode.Point, wrapMode = TextureWrapMode.Clamp };
            _gapTexture.SetPixels32(pixels);
            _gapTexture.Apply(false, true);
            _timeline.texture = _gapTexture;
            _nextPanelStatusRefresh = 0f;
        }

        private void DrawDesktopSession()
        {
            if (_joints == null)
            {
                GUILayout.Label("Hand joints unavailable");
                return;
            }

            bool enabled = GUI.enabled;
            GUILayout.BeginHorizontal();
            GUILayout.Label(_showReplay ? "Hand joint replay" : "Hand joints");
            GUI.enabled = enabled && !_joints.IsRecording && Replay != null;
            if (GUILayout.Button(_showReplay ? "Exit replay" : "Replay saved session"))
                _pendingHandActions += ToggleReplayView;
            GUI.enabled = enabled;
            GUILayout.EndHorizontal();
            GUILayout.Label((_showReplay ? "Live inputs    " : "") + HandStatus);
            if (_showReplay) DrawDesktopReplay();
            else
            {
                GUILayout.BeginHorizontal();
                GUI.enabled = enabled && !_joints.IsRecording;
                bool record = GUILayout.Toggle(_joints.RecordEnabled, "Record");
                if (record != _joints.RecordEnabled) _pendingHandActions += () => SetJointRecord(record);
                GUI.enabled = enabled;
                bool stream = GUILayout.Toggle(_joints.StreamEnabled, "Stream OSC");
                if (stream != _joints.StreamEnabled) _pendingHandActions += () => _joints.StreamEnabled = stream;
                bool preview = GUILayout.Toggle(_joints.ShowSkeleton, "Show skeleton");
                if (preview != _joints.ShowSkeleton) _pendingHandActions += () => _joints.ShowSkeleton = preview;
                GUILayout.EndHorizontal();
                GUILayout.Label(JointHint);
                var color = GUI.contentColor;
                GUI.contentColor = _joints.LeftWarning ? _panelPalette.pending : color;
                GUILayout.Label(_joints.LeftQuality);
                GUI.contentColor = _joints.RightWarning ? _panelPalette.pending : color;
                GUILayout.Label(_joints.RightQuality);
                GUI.contentColor = color;
            }
            GUILayout.Space(8);
            if (GUILayout.Button("Participant Mode  ·  F8 to return"))
                _pendingHandActions += () => _panelLifecycle.ResearcherMode = false;
        }

        private void DrawDesktopReplay()
        {
            bool enabled = GUI.enabled;
            GUILayout.Label(Replay.HasSelection ? Replay.SelectedName : "Saved sessions");
            GUILayout.BeginHorizontal();
            GUI.enabled = enabled && !ReplayActive && Replay.HasSelection;
            if (GUILayout.Button("Previous")) _pendingHandActions += () => Replay.Select(-1);
            if (GUILayout.Button("Next")) _pendingHandActions += () => Replay.Select(1);
            if (GUILayout.Button("Load")) _pendingHandActions += LoadSelection;
            GUI.enabled = enabled && !ReplayActive;
            if (GUILayout.Button("Refresh")) _pendingHandActions += () => Replay.Refresh();
            GUI.enabled = enabled;
            GUILayout.EndHorizontal();
            GUILayout.Label(Replay.Status);
            if (!ReplayReady || _gapTexture == null) return;

            GUILayout.Label(ReplayTime);
            GUILayout.BeginHorizontal();
            GUILayout.Label("L\nR", GUILayout.Width(20), GUILayout.Height(38));
            Rect track = GUILayoutUtility.GetRect(1, 36, GUILayout.ExpandWidth(true));
            GUI.DrawTexture(track, _gapTexture);
            float position = Replay.Progress;
            GUI.DrawTexture(new Rect(track.x + track.width * position - 1, track.y - 1, 3, track.height + 2), Texture2D.whiteTexture);
            float seek = GUI.HorizontalSlider(track, position, 0f, 1f, GUIStyle.none, GUIStyle.none);
            if (seek != position) _pendingHandActions += () => Replay.Seek(seek);
            GUILayout.EndHorizontal();
            GUILayout.Label("Drag to seek    ·    Amber marks tracking gaps");
            GUILayout.BeginHorizontal();
            if (GUILayout.Button("Step back")) _pendingHandActions += () => Replay.Step(-1);
            if (GUILayout.Button(Replay.Playing ? "Pause" : "Play")) _pendingHandActions += () => Replay.TogglePlay();
            if (GUILayout.Button("Step forward")) _pendingHandActions += () => Replay.Step(1);
            GUILayout.EndHorizontal();
            int speed = Array.IndexOf(ReplaySpeeds, Replay.Speed);
            int selected = GUILayout.Toolbar(speed, SpeedLabels);
            if (selected != speed && selected >= 0) _pendingHandActions += () => Replay.Speed = ReplaySpeeds[selected];
        }

        // No raycaster or colliders. Closing the panel must leave a quiet, visible
        // indication of configured live outputs. Participant Mode hides this too.
        private void UpdateHandIndicator()
        {
            bool visible = isActiveAndEnabled && ShowHandStatus && _panelLifecycle != null &&
                _panelLifecycle.HeadsetActive && _panelLifecycle.ResearcherMode && !_panelLifecycle.Visible;
            Camera head = visible ? Camera.main : null;
            if (head == null)
            {
                if (_handIndicator != null) _handIndicator.SetActive(false);
                return;
            }
            if (_handIndicator == null)
            {
                _handIndicator = new GameObject("Hand joint status", typeof(RectTransform), typeof(Canvas), typeof(Image));
                var canvas = _handIndicator.GetComponent<Canvas>();
                canvas.renderMode = RenderMode.WorldSpace;
                var background = _handIndicator.GetComponent<Image>();
                background.raycastTarget = false;
                background.material = Resources.Load<Material>("Mat_SpatialMAS_WorldUI");
                background.color = new Color32(17, 22, 18, 218);
                background.rectTransform.sizeDelta = new Vector2(476, 38);
                _indicatorLabel = CreateWorldText(_handIndicator.transform, "", 17);
                _indicatorLabel.rectTransform.sizeDelta = new Vector2(462, 36);
                _indicatorLabel.text = "Hand joints    " + HandStatus;
            }
            var indicator = _handIndicator.transform;
            if (indicator.parent != head.transform)
            {
                indicator.SetParent(head.transform, false);
                indicator.localScale = Vector3.one * .001f;
                indicator.SetLocalPositionAndRotation(new Vector3(0f, -.42f, 1.1f), Quaternion.identity);
            }
            _handIndicator.SetActive(true);
        }

        private void OnDisable()
        {
            if (_handIndicator != null) _handIndicator.SetActive(false);
        }

        private void OnDestroy()
        {
            if (_handIndicator != null) Destroy(_handIndicator);
            foreach (var mask in _iconMasks) if (mask != null) Destroy(mask);
            if (_gapTexture != null) Destroy(_gapTexture);
        }
    }
}
