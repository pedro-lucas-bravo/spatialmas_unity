using System.Net;
using SpatialMAS.UI;

namespace SpatialMAS.Networking
{
    public partial class OscProtocolRouter
    {
        private SpatialResearcherHUD _researcher;
        private ResearcherView _lastView;
        private int _viewRevision;
        private string _appliedControl = "";
        private bool _researcherSubscribed;

        public void BindResearcher(SpatialResearcherHUD hud)
        {
            _researcher = hud;
            _researcherSubscribed = false;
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
            if (!force && _lastView.Equals(view)) return false;
            _lastView = view;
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
        }
    }
}
