// Lance app\principal.py avec le Python fourni dans runtime\ ; pose d'abord une mise a jour prete (dossier update). Compile par outils\lanceur.cmd
using System; using System.Collections.Generic; using System.Diagnostics; using System.IO; using System.Threading; using System.Windows.Forms;
static class Lanceur {
    static void Dire(string t) { MessageBox.Show(t, "Sonic Battle", MessageBoxButtons.OK, MessageBoxIcon.Error); }
    static void Bouger(string a, string b) {          // un antivirus peut tenir un fichier quelques instants
        for (int i = 0; ; i++) try { if (Directory.Exists(a)) Directory.Move(a, b); else File.Move(a, b); return; } catch (Exception) { if (i >= 40) throw; Thread.Sleep(250); }
    }
    static void Poser(string d) {
        string u = Path.Combine(d, "update"), neuf = Path.Combine(u, @"new\Sonic Battle"), vieux = Path.Combine(u, "old"), pret = Path.Combine(u, "ready");
        if (!Directory.Exists(u)) return;
        if (!File.Exists(pret)) { try { Directory.Delete(u, true); } catch (Exception) { } return; }      // restes d'une mise a jour finie ou abandonnee
        var faits = new List<string[]>();
        try {
            Directory.CreateDirectory(vieux);
            foreach (string n in new[] { "app", "runtime", "README.txt", "Sonic Battle.exe" }) {
                string ici = Path.Combine(d, n), v = Path.Combine(vieux, n), w = Path.Combine(neuf, n);
                if (File.Exists(ici) || Directory.Exists(ici)) { Bouger(ici, v); faits.Add(new[] { v, ici }); }
                Bouger(w, ici); faits.Add(new[] { ici, w });
            }
            File.Delete(pret);
        } catch (Exception e) {
            for (int i = faits.Count - 1; i >= 0; i--) try { Bouger(faits[i][0], faits[i][1]); } catch (Exception) { }
            try { File.Delete(pret); } catch (Exception) { }
            Dire("The update could not be installed. The previous version was kept.\n" + e.Message);
        }
        try { Directory.Delete(u, true); } catch (Exception) { }          // ce programme, encore ouvert, sera efface au prochain lancement
    }
    [STAThread] static void Main(string[] a) {
        string d = AppDomain.CurrentDomain.BaseDirectory, py = Path.Combine(d, @"runtime\pythonw.exe"), jeu = Path.Combine(d, @"app\principal.py"), suite = "";
        int attente = 0;
        for (int i = 0; i < a.Length; i++) if (a[i] == "--wait" && i + 1 < a.Length) int.TryParse(a[++i], out attente); else suite += " \"" + a[i] + "\"";
        if (attente > 0) try { Process.GetProcessById(attente).WaitForExit(30000); } catch (Exception) { }
        Poser(d);
        if (!File.Exists(py) || !File.Exists(jeu)) { Dire("Some files are missing next to this program.\nExtract the whole Sonic Battle folder, then try again."); return; }
        var p = new ProcessStartInfo(py, "-B \"" + jeu + "\"" + suite) { WorkingDirectory = d, UseShellExecute = false };
        try { Process.Start(p); } catch (Exception e) { Dire("Sonic Battle could not start.\n" + e.Message); }
    }
}
