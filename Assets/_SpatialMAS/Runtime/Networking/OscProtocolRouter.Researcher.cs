using System.Net;
using SpatialMAS.Scenarios;
using SpatialMAS.UI;
using UnityEngine;

namespace SpatialMAS.Networking
{
    public partial class OscProtocolRouter
    {
        private SpatialResearcherHUD _researcher;
        private ResearcherView _lastView;
        private int _viewRevision;
        private string _appliedControl = "";
        private bool _researcherSubscribed;
        private bool _packSubscribed;
        private CrowdPack _lastPack;

        public void BindResearcher(SpatialResearcherHUD hud)
        {
            _researcher = hud;
            _researcherSubscribed = false;
            _packSubscribed = false;
            _lastPack = null;
        }

        private void PublishResearcherChanges()
        {
            if (!_registered || !_researcherSubscribed || _researcher == null) return;
            if (CaptureResearcherView()) SendResearcherView();
        }

        // Sample on the main thread, including before applying a request. Local
        // recovery or a headset-side change invalidates an older command.
        private bool CaptureResearcherView(bool force = false)
        {
            var view = _researcher.ReadResearcherView();
            if (!force && _lastView.Equals(view) && _lastPack == _researcher.ActivePack) return false;
            _lastView = view;
            _lastPack = _researcher.ActivePack;
            _appliedControl = "";
            _viewRevision = _viewRevision == int.MaxValue ? 1 : _viewRevision + 1;
            return true;
        }

        private void HandleResearcher(OscMessage msg)
        {
            // The registered listener must also be the sender. This reduces
            // accidental control from other clients, not a substitute for a trusted LAN.
            if (!_registered || msg.Sender == null || msg.Sender.Port != _client.RemotePort ||
                !IPAddress.TryParse(_client.RemoteIp, out var ip) || !msg.Sender.Address.Equals(ip)) return;
            if (_researcher == null)
            {
                ReportError(msg.Address, "Researcher panel unavailable.");
                return;
            }

            string error;
            if (msg.Address == "/researcher/get")
            {
                if (msg.ArgCount != 0)
                {
                    ReportError(msg.Address, "Expected no arguments.");
                    return;
                }
                CaptureResearcherView(!_researcherSubscribed);
                _researcherSubscribed = true;
            }
            else if (msg.Address == "/scenario/pack/get")
            {
                if (!_researcherSubscribed || msg.ArgCount != 0)
                {
                    ReportError(msg.Address, "Request /researcher/get first, then request pack state without arguments.");
                    return;
                }
                _packSubscribed = true;
                if (CaptureResearcherView()) SendResearcherView();
                else SendPackState();
                return;
            }
            else if (msg.Address == "/scenario/pack/load")
            {
                if (!_researcherSubscribed || !_packSubscribed)
                {
                    ReportError(msg.Address, "Check pack support before launching.");
                    return;
                }
                CaptureResearcherView();
                error = LaunchPack(msg);
                if (error == null) CaptureResearcherView(true);
                else ReportError(msg.Address, error);
            }
            else
            {
                if (!_researcherSubscribed)
                {
                    ReportError(msg.Address, "Request /researcher/get first.");
                    return;
                }
                CaptureResearcherView();
                if (msg.ArgCount != 3 || !(msg.Arguments[0] is string key) ||
                    !(msg.Arguments[1] is int value) || !(msg.Arguments[2] is int revision))
                    error = "Expected a key, integer value and integer revision.";
                else if (revision != _viewRevision)
                    error = "Panel changed. Review the current controls before trying again.";
                else
                {
                    error = _researcher.ApplyResearcherControl(key, value);
                    // Consume the revision even when an action like recall does
                    // not alter any flags. A duplicate packet cannot repeat it.
                    CaptureResearcherView(error == null);
                    // Clearing removes objects without changing the active scenario.
                    // Keep a receipt on this revision so a lost reply can be queried.
                    if (error == null) _appliedControl = key;
                }
                if (error != null) ReportError(msg.Address, error);
            }
            SendResearcherView();
        }

        private void SendResearcherView()
        {
            var v = _lastView;
            var mm = v.Center * 1000f;
            SendAndLog(new OscMessage("/researcher/state", 1, _viewRevision, Bit(v.Headset),
                Bit(v.Panel), Bit(v.Participant), v.Tab, Bit(v.Pinned), Bit(v.Paused), Bit(v.AgentIds),
                Bit(v.Skeleton), Bit(v.Diagnostics), v.Scenario, v.Mode, v.Layout, mm.x, mm.y, mm.z,
                _appliedControl));
            if (_packSubscribed) SendPackState();
        }

        // Use the same revision as the panel without changing its v1 packet.
        // Both snapshots are repeatable reads. Only load can replace the scene.
        private void SendPackState()
        {
            SendAndLog(new OscMessage("/scenario/pack/state", CrowdPack.Format, _viewRevision,
                _lastPack?.Token ?? "", _lastPack?.Id ?? "", _lastPack?.Version ?? "",
                _lastPack?.Name ?? "", _lastPack?.Map.Rgb8 ?? ""));
        }

        private string LaunchPack(OscMessage msg)
        {
            var a = msg.Arguments;
            if (a.Length != 16 || !(a[0] is int format) || format != CrowdPack.Format ||
                !(a[1] is int revision) || !(a[2] is string token) || !(a[3] is string id) ||
                !(a[4] is string version) || !(a[5] is string name) ||
                !(a[6] is int scenario) || scenario != 1 || !(a[7] is int layout) ||
                !(a[8] is float x) || !(a[9] is float y) || !(a[10] is float z) ||
                !(a[11] is int count) || !(a[12] is float speed) || !(a[13] is float space) ||
                !(a[14] is float repulsion) || !(a[15] is string rgb))
                return "Expected a format 2 Crowd Avoidance colour map and complete launch settings.";
            if (revision != _viewRevision)
                return "The scene or panel changed. Review the current state before launching.";
            if (!CrowdPack.TryCreate(token, id, version, name, layout, new Vector3(x, y, z),
                count, speed, space, repulsion, rgb, out var pack))
                return "Invalid pack identity, colour map or scenario settings.";
            return _researcher.LaunchPack(pack);
        }
    }
}
