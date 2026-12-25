/* For programs that carry the skill: where its files are in this package. It runs nothing.
     import { skill, startHere, version } from "forkproof";                                                       */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

export const root = dirname(fileURLToPath(import.meta.url));
/** The folder of the skill, the one that holds SKILL.md: copy it to where an agent keeps its skills. */
export const skill = join(root, "skills", "forkproof");
/** The page any AI reads first. */
export const startHere = join(root, "START-HERE.md");
export const version = JSON.parse(readFileSync(join(root, "package.json"), "utf8")).version;
export default { root, skill, startHere, version };
