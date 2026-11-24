// Lance le serveur MCP du projet avec l'interpréteur du venv, quel que soit l'OS.
// .venv/Scripts/python.exe sous Windows, .venv/bin/python ailleurs.
// Node est déjà requis par OpenCode : aucune dépendance supplémentaire.
import { existsSync } from "node:fs";
import { spawn } from "node:child_process";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const racine = join(dirname(fileURLToPath(import.meta.url)), "..");
const candidats = [
  join(racine, ".venv", "Scripts", "python.exe"),
  join(racine, ".venv", "bin", "python"),
];
const python = candidats.find(existsSync);

if (!python) {
  console.error(
    `Aucun interpréteur dans .venv (essayé : ${candidats.join(", ")}).\n` +
      "Créez-le : uv venv --python 3.12 .venv && uv pip install -p .venv -r requirements.txt",
  );
  process.exit(1);
}

const enfant = spawn(python, [join(racine, "outils", "serveur.py")], {
  cwd: racine,
  stdio: "inherit",
  env: { ...process.env, PYTHONUTF8: "1", PYTHONIOENCODING: "utf-8" },
});

enfant.on("exit", (code, signal) => process.exit(signal ? 1 : code ?? 0));
