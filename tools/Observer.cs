// Windows .NET Framework. No connection or GATT code.
using System;
using System.Diagnostics;
using System.IO;
using System.Collections.Generic;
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
    static volatile string end;
    static int count, reports, callbacks;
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
    static readonly Dictionary<string,int> labels = new Dictionary<string,int>();
    static readonly Dictionary<int,string> names = new Dictionary<int,string>();
    static readonly HashSet<int> matched = new HashSet<int>();
    static ulong classic;
    static bool active;
    static int responses;
    static readonly Guid human = new Guid("5052494d-2dab-0541-6972-6f6861424c45");
    static readonly Guid airoha = new Guid("5052494d-2dab-0341-6972-6f6861424c45");

    static void Receive(BluetoothLEAdvertisementWatcher sender,
                        BluetoothLEAdvertisementReceivedEventArgs e) {
        lock (gate) {
            if (end != null) return;
            callbacks++;
            try {
                var ad = e.Advertisement;
                string addressType = e.BluetoothAddressType.ToString();
                string key = addressType + ":" + e.BluetoothAddress;
                if (!labels.ContainsKey(key)) labels.Add(key, labels.Count+1);
                bool known = classic != 0 && classic == e.BluetoothAddress;
                bool named = ad.LocalName == alias || ad.LocalName == "Human Headphones";
                bool service = ad.ServiceUuids.Contains(human);
                bool vendor = ad.ServiceUuids.Contains(airoha);
                var shape = new List<string>();
                var manufacturer = new List<object>();
                var sections = new List<object>();
                foreach (var m in ad.ManufacturerData) {
                    shape.Add("M"+m.Data.Length);
                    if (m.CompanyId == 0xe105 || m.CompanyId == 0x05e1)
                        manufacturer.Add(new {company=m.CompanyId, hex=Hex(m.Data)});
                }
                foreach (var part in ad.DataSections) {
                    shape.Add(part.DataType.ToString("X2")+"."+part.Data.Length);
                    if (part.DataType == 255) {
                        string h = Hex(part.Data);
                        if (h.StartsWith("05E1") || h.StartsWith("E105"))
                            sections.Add(new {type=part.DataType, hex=h});
                    }
                    if (part.DataType == 6 || part.DataType == 7 || part.DataType == 33) {
                        string h = Hex(part.Data);
                        service |= h.Contains(BitConverter.ToString(ReverseUuid(human)).Replace("-",""));
                        vendor |= h.Contains(BitConverter.ToString(ReverseUuid(airoha)).Replace("-",""));
                    }
                }
                var nullList = new List<object>();
                int label = labels[key];
                if (ad.LocalName.Length > 0) names[label] = ad.LocalName;
                if (service && (manufacturer.Count > 0 || sections.Count > 0))
                    matched.Add(label);
                bool target = matched.Contains(label);
                bool response = e.IsScanResponse;
                if (response) responses++;
                // Session-local labels only. Never persist arbitrary names, IDs or UUIDs.
                Record("sample",new {
                    label, targetAddress=target ? e.BluetoothAddress.ToString("X12") : null,
                    lastName=target && names.ContainsKey(label) ? names[label] : null,
                    address_type=addressType, known, named, service, vendor,
                    received=e.Timestamp.UtcDateTime.ToString("o"), response,
                    type=e.AdvertisementType.ToString(), scannable=e.IsScannable,
                    rssi=e.RawSignalStrengthInDBm, nameLength=ad.LocalName.Length,
                    uuidCount=ad.ServiceUuids.Count, shape, manufacturer=service ? manufacturer : nullList, sections=service ? sections : nullList
                });
                if (++reports >= 6000) end = "limit";
            } catch (Exception ex) { end = ex.GetType().Name; }
        }
    }
    static byte[] ReverseUuid(Guid id) {
        string h=id.ToString("N");
        byte[] b=new byte[16];
        for(int i=0;i<16;i++) b[15-i]=Convert.ToByte(h.Substring(i*2,2),16);
        return b;
    }
    public static int Main(string[] args) {
        int seconds;
        if (args.Length != 6 || !int.TryParse(args[1],out seconds) ||
            seconds < 1 || seconds > 60 || string.IsNullOrWhiteSpace(args[2])) return 2;
        if (args[5] != "Passive" && args[5] != "Active") return 2;
        active = args[5] == "Active";
        ulong.TryParse(Environment.GetEnvironmentVariable("HC_CLASSIC"),
            System.Globalization.NumberStyles.HexNumber, null, out classic);
        session = Guid.NewGuid().ToString("N");
        alias = args[2];
        Console.WriteLine(session);
        using (output = new StreamWriter(new FileStream(Path.Combine(args[0],
                    session+".jsonl"), FileMode.CreateNew, FileAccess.Write, FileShare.Read))) {
            output.AutoFlush = true;
            Record("start", new {version="HC1.4.1", commit=args[3], initial=args[4],
                api="WinRT "+args[5], classicProvided=classic!=0, seconds, transport="BLE", action="none"});
            BluetoothLEAdvertisementWatcher w = null;
            Console.CancelKeyPress += (s,e) => { e.Cancel=true; end="cancel"; };
            try {
                w = new BluetoothLEAdvertisementWatcher();
                var mode = active ? BluetoothLEScanningMode.Active : BluetoothLEScanningMode.Passive;
                w.ScanningMode = mode;
                if (w.ScanningMode != mode)
                    throw new InvalidOperationException();
                w.Received += Receive;
                w.Stopped += (s,e) => { lock(gate) if(end==null) end="stopped:"+e.Error; };
                var timer = Stopwatch.StartNew();
                if (end == null) w.Start();
                var startup = Stopwatch.StartNew();
                while (end == null && w.Status == BluetoothLEAdvertisementWatcherStatus.Created
                       && startup.ElapsedMilliseconds < 2500) Thread.Sleep(25);
                lock(gate) Record("status",new {state=w.Status.ToString()});
                while (end == null && timer.ElapsedMilliseconds < seconds*1000-100) {
                    if (w.Status != BluetoothLEAdvertisementWatcherStatus.Started) {
                        end = "unexpected-status:"+w.Status;
                        break;
                    }
                    if (File.Exists(Path.Combine(args[0],session+".stop"))) end="cancel";
                    Thread.Sleep(20);
                }
            } catch (Exception ex) { end=ex.GetType().Name+":"+ex.HResult; }
            finally {
                lock(gate) if(end==null) end="timeout";
                if (w != null) {
                    try { w.Stop(); } catch(Exception ex) { end+=":"+ex.GetType().Name; }
                }
                Record("stop",new {reason=end, reports, callbacks, responses, labels=labels.Count});
                Console.WriteLine(end+" reports="+reports+" callbacks="+callbacks);
            }
        }
        return end=="timeout" ? 0 : 1;
    }
}
