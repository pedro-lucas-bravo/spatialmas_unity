using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Threading.Tasks;
using SpatialMAS.Logging;

namespace SpatialMAS.XR
{
    /// <summary>Read-only, recorded-world skeleton source. The caller draws Current and never feeds it to XR input.</summary>
    public sealed class HandJointReplay : IDisposable
    {
        private const double GapMs = 100;
        private readonly DataRecordingService _recorder;
        private readonly List<FileInfo> _files = new List<FileInfo>();
        private readonly HandJointFrame _frame = new HandJointFrame();
        private int _selection;
        private int _decoded = -1;
        private float _speed = 1;
        private IndexedFile _file;

        public bool Active => _file != null;
        public bool Loading { get; private set; }
        public bool Playing { get; private set; }
        public string Status { get; private set; }
        public bool HasSelection => _files.Count > 0;
        public string SelectedName => HasSelection ? _files[_selection].Directory.Name : "";
        public int Count => Active && !Loading ? _file.Samples.Count : 0;
        public int Index { get; private set; } = -1;
        public double DurationMs => Count == 0 ? 0 : _file.Samples[Count - 1].Time;
        public double PositionMs { get; private set; }
        public float Progress => DurationMs > 0 ? (float)(PositionMs / DurationMs) : 0;
        public float Speed
        {
            get => _speed;
            set { if (value == .25f || value == .5f || value == 1f || value == 2f) _speed = value; }
        }

        /// <summary>Borrowed until the next seek, step or tick. Null during loading or between discontinuous samples.</summary>
        public HandJointFrame Current { get; private set; }

        public HandJointReplay(DataRecordingService recorder)
        {
            _recorder = recorder ?? throw new ArgumentNullException(nameof(recorder));
            Refresh();
        }

        public void Refresh()
        {
            if (Active) return;
            _files.Clear();
            _selection = 0;
            try
            {
                foreach (FileInfo file in _recorder.GetRecordedCsvFiles())
                    if (file.Name == HandJointCsv.FileName && file.DirectoryName != _recorder.LogsDirectory &&
                        DataRecordingService.TryParseSessionTimestamp(file.Directory.Name, out _))
                        _files.Add(file);
                Status = HasSelection ? "Ready to load" : "No joint sessions";
            }
            catch (Exception) { Status = "Cannot list sessions"; }
        }

        public void Select(int delta)
        {
            if (Active || !HasSelection) return;
            _selection = (_selection + delta % _files.Count + _files.Count) % _files.Count;
            Status = "Ready to load";
        }

        public void Load()
        {
            if (Active || !HasSelection) return;
            if (!_recorder.TryBeginHandReplay())
            {
                Status = "Stop recording before replay";
                return;
            }
            try
            {
                // Recheck the recorder's allow-list in case the selected file was removed or replaced by a link.
                string path = _files[_selection].FullName;
                if (!Array.Exists(_recorder.GetRecordedCsvFiles(), entry => entry.FullName == path))
                    throw new FileNotFoundException();
                _file = new IndexedFile(path);
                Loading = true;
                Status = "Indexing session…";
            }
            catch (Exception)
            {
                _recorder.EndHandReplay();
                Status = "Cannot open session";
            }
        }

        public void Close()
        {
            if (!Active) return;
            _file.Dispose();
            _file = null;
            Loading = Playing = false;
            Index = _decoded = -1;
            Current = null;
            PositionMs = 0;
            Status = "Ready to load";
            _recorder.EndHandReplay();
        }

        public void Dispose() => Close();

        public void Tick(float unscaledDeltaTime)
        {
            if (Loading)
            {
                if (!_file.Indexing.IsCompleted) return;
                Loading = false;
                if (_file.Indexing.IsFaulted)
                {
                    Exception error = _file.Indexing.Exception.GetBaseException();
                    Close();
                    Status = error is InvalidDataException ? error.Message : "Cannot read session";
                }
                else Show(0, 0);
                return;
            }
            if (!Playing || !float.IsFinite(unscaledDeltaTime) || unscaledDeltaTime <= 0) return;
            double time = Math.Min(DurationMs, PositionMs + unscaledDeltaTime * 1000d * Speed);
            if (time >= DurationMs) Playing = false;
            Show(At(time), time);
        }

        public void TogglePlay()
        {
            if (Count < 2) return;
            Playing = !Playing;
            if (Playing && PositionMs >= DurationMs) Show(0, 0);
            else Show(Index, PositionMs);
        }

        public void Step(int delta)
        {
            if (Count == 0) return;
            Playing = false;
            // Inside a break, a backward step should land on the last sample before it.
            int sample = (int)Math.Clamp((long)Index + delta + (Current == null && delta < 0 ? 1 : 0), 0, Count - 1);
            Show(sample, _file.Samples[sample].Time);
        }

        public void Seek(float normalized)
        {
            if (Count == 0 || !float.IsFinite(normalized)) return;
            Playing = false;
            double time = Math.Clamp(normalized, 0f, 1f) * DurationMs;
            int sample = At(time);
            // Round-trip a slider set to a sample time despite its single-precision position.
            if (sample + 1 < Count && (float)(_file.Samples[sample + 1].Time / DurationMs) == normalized)
                ++sample;
            if (DurationMs > 0 && (float)(_file.Samples[sample].Time / DurationMs) == normalized)
                time = _file.Samples[sample].Time;
            Show(sample, time);
        }

        // Prefix counts make even a sub-pixel one-frame loss visible without rescanning the session.
        public bool HasGap(bool left, float fromNormalized, float toNormalized)
        {
            if (Count == 0) return false;
            int first = At(Math.Clamp(fromNormalized, 0f, 1f) * DurationMs);
            int last = At(Math.Clamp(toNormalized, 0f, 1f) * DurationMs);
            Sample before = first == 0 ? default : _file.Samples[first - 1];
            Sample through = _file.Samples[last];
            return left ? through.LeftGaps > before.LeftGaps : through.RightGaps > before.RightGaps;
        }

        private int At(double time)
        {
            int lo = 0, hi = Count;
            while (lo + 1 < hi)
            {
                int mid = lo + (hi - lo) / 2;
                if (_file.Samples[mid].Time <= time) lo = mid;
                else hi = mid;
            }
            return lo;
        }

        private void Show(int index, double time)
        {
            Index = index;
            PositionMs = time;
            Sample sample = _file.Samples[index];
            if (sample.CutAfter && time > sample.Time)
            {
                Current = null;
                Status = "Tracking gap";
                return;
            }
            if (_decoded != index)
            {
                try
                {
                    _file.Read(sample, _frame);
                    // The CSV decoder already rejects stale and controller-generated measurements.
                    if (!_frame.CoordinatesValid)
                    {
                        _frame.Left.Clear();
                        _frame.Right.Clear();
                    }
                    _decoded = index;
                }
                catch (Exception)
                {
                    Close();
                    Status = $"Invalid sample {index + 1}";
                    return;
                }
            }
            Current = _frame;
            Status = (_frame.Left.Valid | _frame.Right.Valid) == 0 ? "No valid hands" : Playing ? "Playing" : "Paused";
        }

        private struct Sample
        {
            public long Offset;
            public double Time;
            public int Length, LeftGaps, RightGaps;
            public bool CutAfter;
        }

        // One read-only handle, two reusable buffers and a compact index. No frame array or retained row strings.
        private sealed class IndexedFile : IDisposable
        {
            private readonly FileStream _stream;
            private readonly byte[] _bytes = new byte[65536];
            private readonly char[] _text = new char[65536];
            private volatile bool _cancel;
            private int _revision;
            private double _startMs;
            private long _blockOffset;
            private int _blockSize;
            public readonly List<Sample> Samples = new List<Sample>();
            public readonly Task Indexing;

            public IndexedFile(string path)
            {
                _stream = new FileStream(path, FileMode.Open, FileAccess.Read, FileShare.Read | FileShare.Delete);
                try { Indexing = Task.Run(BuildIndex); }
                catch { _stream.Dispose(); throw; }
            }

            private ReadOnlySpan<char> Decode(int start, int length)
            {
                int count = Encoding.UTF8.GetChars(_bytes, start, length, _text, 0);
                return _text.AsSpan(0, count);
            }

            private void BuildIndex()
            {
                long offset = 0;
                int pending = 0;
                while (!_cancel)
                {
                    int read = _stream.Read(_bytes, pending, _bytes.Length - pending);
                    int total = pending + read;
                    int start = 0;
                    while (start < total && !_cancel)
                    {
                        int end = Array.IndexOf(_bytes, (byte)'\n', start, total - start);
                        if (end < 0 && read > 0) break; // Carry an incomplete row into the next block.
                        if (end < 0) end = total;
                        int length = end - start;
                        if (length > 0 && _bytes[end - 1] == '\r') --length;
                        IndexRow(offset + start, length, Decode(start, length));
                        start = Math.Min(end + 1, total);
                    }
                    if (read == 0) break;
                    offset += start;
                    pending = total - start;
                    if (pending == _bytes.Length) throw new InvalidDataException("Joint row too long");
                    if (pending > 0) Buffer.BlockCopy(_bytes, start, _bytes, 0, pending);
                }
                if (!_cancel && Samples.Count == 0) throw new InvalidDataException("No joint samples");
            }

            private void IndexRow(long offset, int length, ReadOnlySpan<char> line)
            {
                if (offset == 0)
                {
                    if (line.Length > 0 && line[0] == '\uFEFF') line = line.Slice(1);
                    if (!line.SequenceEqual(HandJointCsv.Header.AsSpan()))
                        throw new InvalidDataException("Unsupported joint CSV");
                    return;
                }

                Sample previous = Samples.Count == 0 ? default : Samples[Samples.Count - 1];
                if (!HandJointCsv.TryReadIndex(line, out double ms, out bool left, out bool right, out int rev) ||
                    ms - _startMs < previous.Time)
                    throw new InvalidDataException($"Invalid sample {Samples.Count + 1}");
                if (Samples.Count == 0) _startMs = ms;
                else if (rev != _revision || ms - _startMs - previous.Time > GapMs)
                {
                    previous.CutAfter = true;
                    ++previous.LeftGaps;
                    ++previous.RightGaps;
                    Samples[Samples.Count - 1] = previous;
                }
                _revision = rev;
                Samples.Add(new Sample
                {
                    Time = ms - _startMs, Offset = offset, Length = length,
                    LeftGaps = previous.LeftGaps + (left ? 1 : 0),
                    RightGaps = previous.RightGaps + (right ? 1 : 0)
                });
            }

            public void Read(Sample sample, HandJointFrame target)
            {
                // Reuse read-ahead across ticks even when playback skips observations.
                if (sample.Offset < _blockOffset || sample.Offset + sample.Length > _blockOffset + _blockSize)
                {
                    _stream.Position = _blockOffset = sample.Offset;
                    _blockSize = 0;
                    while (_blockSize < sample.Length)
                    {
                        int read = _stream.Read(_bytes, _blockSize, _bytes.Length - _blockSize);
                        if (read == 0) throw new EndOfStreamException();
                        _blockSize += read;
                    }
                }
                int start = (int)(sample.Offset - _blockOffset);
                if (!HandJointCsv.TryParse(Decode(start, sample.Length), target)) throw new InvalidDataException();
            }

            public void Dispose()
            {
                _cancel = true;
                if (Indexing.IsCompleted) Release(Indexing);
                else Indexing.ContinueWith(Release, TaskScheduler.Default);
            }

            private void Release(Task task)
            {
                _ = task.Exception; // A close during indexing can race a read error.
                _stream.Dispose();
            }
        }
    }
}
