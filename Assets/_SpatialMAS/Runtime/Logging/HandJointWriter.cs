using System;
using System.Collections.Generic;
using System.IO;
using System.Threading;
using SpatialMAS.XR;

namespace SpatialMAS.Logging
{
    /// <summary>One ordered writer per opted-in session. Producers are serialized by the recorder lock.</summary>
    internal sealed class HandJointWriter : IDisposable
    {
        private readonly StreamWriter _output;
        private readonly Thread _thread;
        private readonly Queue<HandJointFrame> _pending = new Queue<HandJointFrame>();
        private readonly Stack<HandJointFrame> _free = new Stack<HandJointFrame>();
        private bool _closing, _busy;
        private Exception _failure;

        public HandJointWriter(StreamWriter output)
        {
            _output = output;
            // Bounded memory. Backpressure is preferable to silently dropping a research observation.
            for (int i = 0; i < 128; i++) _free.Push(new HandJointFrame());
            _thread = new Thread(Run) { IsBackground = true, Name = "SpatialMAS joint CSV" };
            _thread.Start();
        }

        public void Append(HandJointFrame frame)
        {
            lock (_pending)
            {
                while (_free.Count == 0 && _failure == null) Monitor.Wait(_pending);
                Check();
                var copy = _free.Pop();
                frame.CopyTo(copy);
                _pending.Enqueue(copy);
                Monitor.PulseAll(_pending);
            }
        }

        private void Run()
        {
            try
            {
                while (true)
                {
                    HandJointFrame frame;
                    lock (_pending)
                    {
                        while (_pending.Count == 0 && !_closing) Monitor.Wait(_pending);
                        if (_pending.Count == 0) return;
                        frame = _pending.Dequeue();
                        _busy = true;
                    }
                    _output.WriteLine(HandJointCsv.Format(frame));
                    lock (_pending)
                    {
                        _free.Push(frame);
                        _busy = false;
                        Monitor.PulseAll(_pending);
                    }
                }
            }
            catch (Exception e)
            {
                lock (_pending) { _failure = e; Monitor.PulseAll(_pending); }
            }
        }

        public void Drain()
        {
            lock (_pending)
            {
                while ((_pending.Count != 0 || _busy) && _failure == null) Monitor.Wait(_pending);
                Check();
            }
        }

        private void Check()
        {
            if (_failure != null) throw new IOException("Failed to write hand joints.", _failure);
        }

        public void Dispose()
        {
            lock (_pending) { _closing = true; Monitor.PulseAll(_pending); }
            _thread.Join();
            Check();
        }
    }
}
