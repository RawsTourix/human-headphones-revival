// Windows .NET Framework. No connection or GATT code.
using System;
using System.Diagnostics;
using System.IO;
using System.Threading;
using System.Web.Script.Serialization;
using Windows.Devices.Bluetooth.Advertisement;
using Windows.Storage.Streams;

class Observer {
    static readonly object gate = new object();
    static readonly Stopwatch clock = Stopwatch.StartNew();
    static readonly JavaScriptSerializer json = new JavaScriptSerializer();
    static StreamWriter output;
    static string session, alias;
    static ulong? first;
    static string firstRole;
    static volatile string end;
    static int count, reports, callbacks, e105, matchingName, matchingService, alternate, reversed, airoha;
    static void Record(string kind, object data) {
        output.WriteLine(json.Serialize(new {
            session, utc=DateTime.UtcNow.ToString("o"),
            t_ns=clock.Elapsed.Ticks*100, order=count++, kind, data
        }));
    }
    static string Hex(IBuffer buffer) {
        using (var reader = DataReader.FromBuffer(buffer)) {
            byte[] b = new byte[buffer.Length];
            reader.ReadBytes(b);
            return BitConverter.ToString(b).Replace("-", "");
        }
    }
    static void Receive(BluetoothLEAdvertisementWatcher sender,
                        BluetoothLEAdvertisementReceivedEventArgs e) {
        lock (gate) {
            if (end != null) return;
            try {
                var ad = e.Advertisement;
                callbacks++;
                bool signature = false;
                string roleCode = null;
                foreach (var m in ad.ManufacturerData) {
                    if (m.CompanyId == 0x05e1) reversed++;
                    if (m.Data.Length == 5 && ((m.CompanyId & 255) == 0x52 ||
                        (m.CompanyId & 255) == 0x4c)) alternate++;
                    if (m.CompanyId == 0xe105) {
                        e105++;
                        if (m.Data.Length != 5) continue;
                        string h = Hex(m.Data);
                        if (!h.StartsWith("52") && !h.StartsWith("4C")) continue;
                        signature = true;
                        if (roleCode != null && roleCode != h.Substring(0,2)) {
                            end = "ambiguous";
                            return;
                        }
                        roleCode = h.Substring(0,2);
                    }
                }
                if (ad.ServiceUuids.Contains(
                    new Guid("5052494d-2dab-0341-6972-6f6861424c45"))) airoha++;
                bool service = ad.ServiceUuids.Contains(
                    new Guid("5052494d-2dab-0541-6972-6f6861424c45"));
                bool named = ad.LocalName == alias || ad.LocalName == "Human Headphones";
                if (named) matchingName++;
                if (service) matchingService++;
                if (!signature && !(service && named)) return;
                if ((first.HasValue && first.Value != e.BluetoothAddress) ||
                    (firstRole != null && roleCode != null && firstRole != roleCode)) {
                    end = "ambiguous";
                    return;
                }
                first = e.BluetoothAddress;
                firstRole = firstRole ?? roleCode;
                var manufacturer = new System.Collections.Generic.List<object>();
                foreach (var m in ad.ManufacturerData)
                    manufacturer.Add(new {company=m.CompanyId, hex=Hex(m.Data)});
                var sections = new System.Collections.Generic.List<object>();
                foreach (var part in ad.DataSections)
                    sections.Add(new {type=part.DataType, hex=Hex(part.Data)});
                Record("advertisement", new {
                    address=e.BluetoothAddress.ToString("X12"),
                    address_type=e.BluetoothAddressType.ToString(),
                    received=e.Timestamp.UtcDateTime.ToString("o"),
                    rssi=e.RawSignalStrengthInDBm, type=e.AdvertisementType.ToString(),
                    name=ad.LocalName, uuids=ad.ServiceUuids, manufacturer, sections,
                    signature, service, named, direction="RX", side="?", role="?"
                });
                if (++reports >= 1000) end = "limit";
            } catch (Exception ex) { end = ex.GetType().Name; }
        }
    }
    public static int Main(string[] args) {
        int seconds;
        if (args.Length != 5 || !int.TryParse(args[1],out seconds) ||
            seconds < 1 || seconds > 60 || string.IsNullOrWhiteSpace(args[2])) return 2;
        session = Guid.NewGuid().ToString("N");
        alias = args[2];
        Console.WriteLine(session);
        using (output = new StreamWriter(new FileStream(Path.Combine(args[0],
                    session+".jsonl"), FileMode.CreateNew, FileAccess.Write, FileShare.Read))) {
            output.AutoFlush = true;
            Record("start", new {version="HC1.3", commit=args[3], initial=args[4],
                api="WinRT Passive", seconds, transport="BLE", action="none"});
            BluetoothLEAdvertisementWatcher w = null;
            Console.CancelKeyPress += (s,e) => { e.Cancel=true; end="cancel"; };
            try {
                w = new BluetoothLEAdvertisementWatcher();
                w.ScanningMode = BluetoothLEScanningMode.Passive;
                if (w.ScanningMode != BluetoothLEScanningMode.Passive)
                    throw new InvalidOperationException();
                w.Received += Receive;
                w.Stopped += (s,e) => { lock(gate) if(end==null) end="stopped:"+e.Error; };
                if (end == null) w.Start();
                var startup = Stopwatch.StartNew();
                while (end == null && w.Status == BluetoothLEAdvertisementWatcherStatus.Created
                       && startup.ElapsedMilliseconds < 2500) Thread.Sleep(25);
                lock(gate) Record("status",new {state=w.Status.ToString()});
                var timer = Stopwatch.StartNew();
                while (end == null && timer.ElapsedMilliseconds < seconds*1000) {
                    if (w.Status != BluetoothLEAdvertisementWatcherStatus.Started) {
                        end = "unexpected-status:"+w.Status;
                        break;
                    }
                    Thread.Sleep(25);
                }
            } catch (Exception ex) { end=ex.GetType().Name+":"+ex.HResult; }
            finally {
                lock(gate) if(end==null) end="timeout";
                if (w != null) {
                    try { w.Stop(); } catch(Exception ex) { end+=":"+ex.GetType().Name; }
                }
                Record("stop",new {reason=end, reports, callbacks, e105, matchingName, matchingService, alternate, reversed, airoha});
                Console.WriteLine(end+" reports="+reports+" callbacks="+callbacks);
            }
        }
        return end=="timeout" ? 0 : 1;
    }
}
