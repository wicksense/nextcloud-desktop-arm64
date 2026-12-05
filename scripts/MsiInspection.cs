// SPDX-License-Identifier: GPL-2.0-or-later
using System;
using System.Collections.Generic;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;

public sealed class MsiInspection : IDisposable
{
    [DllImport("msi.dll", CharSet=CharSet.Unicode)] static extern uint MsiOpenDatabase(string path, IntPtr mode, out uint db);
    [DllImport("msi.dll", CharSet=CharSet.Unicode)] static extern uint MsiDatabaseOpenView(uint db, string query, out uint view);
    [DllImport("msi.dll")] static extern uint MsiViewExecute(uint view, uint record);
    [DllImport("msi.dll")] static extern uint MsiViewFetch(uint view, out uint record);
    [DllImport("msi.dll", CharSet=CharSet.Unicode)] static extern uint MsiRecordGetString(uint record, uint field, StringBuilder text, ref uint size);
    [DllImport("msi.dll")] static extern uint MsiRecordReadStream(uint record, uint field, byte[] data, ref uint size);
    [DllImport("msi.dll")] static extern uint MsiCloseHandle(uint handle);
    [DllImport("msi.dll", CharSet=CharSet.Unicode)] static extern uint MsiGetSummaryInformation(uint db, string path, uint count, out uint summary);
    [DllImport("msi.dll", CharSet=CharSet.Unicode)] static extern uint MsiSummaryInfoGetProperty(uint summary, uint property, out uint type, out int value, IntPtr time, StringBuilder text, ref uint size);
    uint database;
    static void Check(uint code) { if (code != 0) throw new IOException("Windows Installer API error " + code); }
    public MsiInspection(string path) { Check(MsiOpenDatabase(path, IntPtr.Zero, out database)); }
    static string Field(uint record, uint index) {
        uint size = 32767;
        var text = new StringBuilder((int)size + 1);
        Check(MsiRecordGetString(record, index, text, ref size));
        return text.ToString();
    }
    public string Template() {
        uint summary;
        Check(MsiGetSummaryInformation(database, null, 0, out summary));
        try {
            uint size = 1024, type; int value;
            var text = new StringBuilder((int)size + 1);
            Check(MsiSummaryInfoGetProperty(summary, 7, out type, out value, IntPtr.Zero, text, ref size));
            return text.ToString();
        } finally { MsiCloseHandle(summary); }
    }
    public int MinimumInstallerVersion() {
        uint summary;
        Check(MsiGetSummaryInformation(database, null, 0, out summary));
        try {
            uint size = 1024, type; int value;
            var text = new StringBuilder((int)size + 1);
            Check(MsiSummaryInfoGetProperty(summary, 14, out type, out value, IntPtr.Zero, text, ref size));
            return value;
        } finally { MsiCloseHandle(summary); }
    }
    public List<string[]> Rows(string sql, uint columns) {
        uint view; Check(MsiDatabaseOpenView(database, sql, out view));
        var rows = new List<string[]>();
        try {
            Check(MsiViewExecute(view, 0)); uint record;
            uint code;
            while ((code = MsiViewFetch(view, out record)) == 0) {
                try {
                    var row = new string[columns];
                    for (uint i = 0; i < columns; i++) row[i] = Field(record, i + 1);
                    rows.Add(row);
                } finally { MsiCloseHandle(record); }
            }
            if (code != 259) Check(code);
        } finally { MsiCloseHandle(view); }
        return rows;
    }
    public void ExtractBinaries(string directory) {
        Directory.CreateDirectory(directory);
        uint view; Check(MsiDatabaseOpenView(database, "SELECT `Name`, `Data` FROM `Binary`", out view));
        try {
            Check(MsiViewExecute(view, 0)); uint record, code;
            while ((code = MsiViewFetch(view, out record)) == 0) {
                try {
                    string name = Field(record, 1);
                    if (name.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0 || name == "." || name == "..") throw new IOException("Unsafe Binary name");
                    using (var output = File.Create(Path.Combine(directory, name + ".bin"))) {
                        var data = new byte[65536];
                        for (;;) {
                            uint size = (uint)data.Length;
                            Check(MsiRecordReadStream(record, 2, data, ref size));
                            if (size == 0) break;
                            output.Write(data, 0, (int)size);
                        }
                    }
                } finally { MsiCloseHandle(record); }
            }
            if (code != 259) Check(code);
        } finally { MsiCloseHandle(view); }
    }
    public void Dispose() { if (database != 0) { MsiCloseHandle(database); database = 0; } }
}
