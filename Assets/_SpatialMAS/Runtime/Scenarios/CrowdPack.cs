using System.Globalization;
using System.Text.RegularExpressions;
using SpatialMAS.Core;
using UnityEngine;

namespace SpatialMAS.Scenarios
{
    /// <summary>
    /// A single-row RGB8 image, ordered from distant to near. Decode once at load
    /// time. Crowd Avoidance samples it on the CPU with no file or GPU access.
    /// </summary>
    public sealed class ProximityColourMap
    {
        private readonly Color[] _pixels;
        public string Rgb8 { get; }

        private ProximityColourMap(string rgb, Color[] pixels)
        {
            Rgb8 = rgb;
            _pixels = pixels;
        }

        public static bool TryLoad(string rgb, out ProximityColourMap map)
        {
            map = null;
            if (rgb == null || rgb.Length < 12 || rgb.Length > 64 * 6 || rgb.Length % 6 != 0 ||
                !Regex.IsMatch(rgb, @"\A[0-9a-fA-F]+\z")) return false;

            var pixels = new Color[rgb.Length / 6];
            for (int i = 0; i < pixels.Length; i++)
            {
                int value = int.Parse(rgb.Substring(i * 6, 6), NumberStyles.HexNumber, CultureInfo.InvariantCulture);
                pixels[i] = new Color32((byte)(value >> 16), (byte)(value >> 8), (byte)value, 255);
            }
            map = new ProximityColourMap(rgb.ToLowerInvariant(), pixels);
            return true;
        }

        public Color Sample(float proximity)
        {
            if (!(proximity > 0f)) return _pixels[0];
            float x = Mathf.Clamp01(proximity) * (_pixels.Length - 1);
            int left = Mathf.Min((int)x, _pixels.Length - 2);
            return Color.Lerp(_pixels[left], _pixels[left + 1], x - left);
        }
    }

    /// <summary>Validated, immutable inputs for one format 2 launch. Never a script or a file path.</summary>
    public sealed class CrowdPack
    {
        public const int Format = 2;
        public string Token { get; }
        public string Id { get; }
        public string Version { get; }
        public string Name { get; }
        public ScenarioLayout Layout { get; }
        public Vector3 CenterMeters { get; }
        public int Count { get; }
        public float Speed { get; }
        public float PersonalSpace { get; }
        public float Repulsion { get; }
        public ProximityColourMap Map { get; }

        private CrowdPack(string token, string id, string version, string name, ScenarioLayout layout,
            Vector3 center, int count, float speed, float space, float repulsion, ProximityColourMap map)
        {
            Token = token;
            Id = id;
            Version = version;
            Name = name;
            Layout = layout;
            CenterMeters = center;
            Count = count;
            Speed = speed;
            PersonalSpace = space;
            Repulsion = repulsion;
            Map = map;
        }

        public static bool TryCreate(string token, string id, string version, string name, int layout,
            Vector3 centerMm, int count, float speed, float space, float repulsion, string rgb, out CrowdPack pack)
        {
            pack = null;
            if (token == null || token.Length != 32 || !Regex.IsMatch(token, @"\A[0-9a-f]{32}\z") ||
                id == null || id.Length > 64 || !Regex.IsMatch(id, @"\A[a-z0-9][a-z0-9.-]*\z") ||
                version == null || version.Length > 20 ||
                !Regex.IsMatch(version, @"\A(0|[1-9][0-9]{0,5})(\.(0|[1-9][0-9]{0,5})){2}\z") ||
                name == null || name.Length > 64 || name != name.Trim() ||
                !Regex.IsMatch(name, @"\A[\p{L}\p{N}][\p{L}\p{M}\p{N} ._()'-]*\z") ||
                (layout != 0 && layout != 1) ||
                !(Mathf.Abs(centerMm.x) <= 100000f && Mathf.Abs(centerMm.y) <= 100000f &&
                  Mathf.Abs(centerMm.z) <= 100000f) ||
                count < 4 || count > 120 || !(speed >= 0.1f && speed <= 3f) ||
                !(space >= 0.2f && space <= 2.5f) || !(repulsion >= 0f && repulsion <= 10f) ||
                !ProximityColourMap.TryLoad(rgb, out var map)) return false;
            pack = new CrowdPack(token, id, version, name, (ScenarioLayout)layout, centerMm / 1000f,
                count, speed, space, repulsion, map);
            return true;
        }
    }
}
