// Loaded by the owning interactive Copilot CLI; no separate agent is started.
import { homedir } from "node:os";
import { pathToFileURL } from "node:url";
import { join } from "node:path";
await import(pathToFileURL(join(homedir(), ".local/opt/coucou/0.5.1-mochi.14/usr/lib/Coucou/copilot/extension.mjs")).href);
