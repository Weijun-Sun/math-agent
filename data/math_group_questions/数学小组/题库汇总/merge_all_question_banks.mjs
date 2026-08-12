import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";

const rootDir = path.dirname(fileURLToPath(import.meta.url));
const outputName = "math_kb_all_deduplicated.jsonl";
const outputPath = path.join(rootDir, outputName);

async function findInputFiles(directory) {
  const entries = await fs.readdir(directory, { withFileTypes: true });
  const files = [];

  for (const entry of entries) {
    const fullPath = path.join(directory, entry.name);
    if (entry.isDirectory()) {
      files.push(...await findInputFiles(fullPath));
      continue;
    }

    const extension = path.extname(entry.name).toLowerCase();
    if ((extension === ".json" || extension === ".jsonl") && entry.name !== outputName) {
      files.push(fullPath);
    }
  }

  return files;
}

function scanJsonObjects(text, filePath) {
  const records = [];
  let repairedObjects = 0;
  let objectStart = -1;
  let objectDepth = 0;
  let inString = false;
  let escaped = false;

  for (let index = 0; index < text.length; index++) {
    const character = text[index];

    if (inString) {
      if (escaped) {
        escaped = false;
      } else if (character === "\\") {
        escaped = true;
      } else if (character === '"') {
        inString = false;
      }
      continue;
    }

    if (character === '"') {
      inString = true;
      continue;
    }

    if (character === "{") {
      if (objectDepth === 0) {
        objectStart = index;
      }
      objectDepth++;
      continue;
    }

    if (character === "}" && objectDepth > 0) {
      objectDepth--;
      if (objectDepth === 0) {
        const objectText = text.slice(objectStart, index + 1);
        try {
          records.push(JSON.parse(objectText));
        } catch (error) {
          try {
            records.push(JSON.parse(repairInvalidJsonEscapes(objectText)));
            repairedObjects++;
          } catch {
            throw new Error(`Invalid JSON object in ${filePath} at character ${objectStart}: ${error.message}`);
          }
        }
        objectStart = -1;
      }
    }
  }

  if (objectDepth !== 0 || inString) {
    throw new Error(`Incomplete JSON object in ${filePath}`);
  }
  if (records.length === 0) {
    throw new Error(`No JSON records found in ${filePath}`);
  }

  return { records, repairedObjects };
}

function repairInvalidJsonEscapes(text) {
  let repaired = "";
  let inString = false;

  for (let index = 0; index < text.length; index++) {
    const character = text[index];
    if (!inString) {
      repaired += character;
      if (character === '"') {
        inString = true;
      }
      continue;
    }

    if (character === '"') {
      repaired += character;
      inString = false;
      continue;
    }

    if (character !== "\\") {
      repaired += character;
      continue;
    }

    const nextCharacter = text[index + 1];
    const hasSimpleEscape = '"\\/bfnrt'.includes(nextCharacter);
    const hasUnicodeEscape = nextCharacter === "u" && /^[0-9a-fA-F]{4}$/.test(text.slice(index + 2, index + 6));
    if (hasSimpleEscape || hasUnicodeEscape) {
      repaired += character + nextCharacter;
      index++;
    } else {
      repaired += "\\\\";
    }
  }

  return repaired;
}

function parseRecords(text, filePath) {
  const cleanedText = text.replace(/^\uFEFF/, "").trim();
  try {
    const parsed = JSON.parse(cleanedText);
    if (Array.isArray(parsed)) {
      return { records: parsed, recovered: false, repairedObjects: 0 };
    }
    return { records: [parsed], recovered: false, repairedObjects: 0 };
  } catch {
    const { records, repairedObjects } = scanJsonObjects(cleanedText, filePath);
    return { records, recovered: true, repairedObjects };
  }
}

function getFirstDefined(record, fieldNames) {
  for (const fieldName of fieldNames) {
    if (record[fieldName] !== undefined && record[fieldName] !== null) {
      return record[fieldName];
    }
  }
  return "";
}

function asText(value) {
  if (typeof value === "string") {
    return value;
  }
  if (value === undefined || value === null) {
    return "";
  }
  if (typeof value === "object") {
    return JSON.stringify(value);
  }
  return String(value);
}

function normalizeProblem(problem) {
  return problem
    .normalize("NFKC")
    .replace(/\s+/gu, " ")
    .trim();
}

const inputFiles = (await findInputFiles(rootDir)).sort((left, right) =>
  left.localeCompare(right, "zh-CN"),
);

const uniqueRecords = [];
const recordsByProblem = new Map();
const fileStats = [];
let totalInputRecords = 0;
let skippedWithoutProblem = 0;
let duplicateCount = 0;
let duplicateAnswerConflictCount = 0;

for (const inputPath of inputFiles) {
  const text = await fs.readFile(inputPath, "utf8");
  const { records, recovered, repairedObjects } = parseRecords(text, inputPath);
  let acceptedFromFile = 0;
  let duplicatesFromFile = 0;

  for (const sourceRecord of records) {
    totalInputRecords++;
    const problem = asText(getFirstDefined(sourceRecord, ["problem", "题目"]));
    if (problem.trim() === "") {
      skippedWithoutProblem++;
      continue;
    }

    const answer = asText(getFirstDefined(sourceRecord, ["answer", "最终答案"]));
    const subject = asText(getFirstDefined(sourceRecord, ["subject", "数学大类"]));
    const source = asText(getFirstDefined(sourceRecord, ["source"])) || "math_kb";
    const problemKey = normalizeProblem(problem);
    const existing = recordsByProblem.get(problemKey);

    if (existing) {
      duplicateCount++;
      duplicatesFromFile++;
      if (normalizeProblem(existing.answer) !== normalizeProblem(answer)) {
        duplicateAnswerConflictCount++;
      }
      continue;
    }

    const record = { problem, answer, subject, source };
    recordsByProblem.set(problemKey, record);
    uniqueRecords.push(record);
    acceptedFromFile++;
  }

  fileStats.push({
    file: path.relative(rootDir, inputPath),
    records: records.length,
    accepted: acceptedFromFile,
    duplicates: duplicatesFromFile,
    recovered,
    repairedObjects,
  });
}

const outputLines = uniqueRecords.map((record, idx) => JSON.stringify({ idx, ...record }));
await fs.writeFile(outputPath, `${outputLines.join("\n")}\n`, "utf8");

const summary = {
  outputPath,
  inputFiles: inputFiles.length,
  totalInputRecords,
  skippedWithoutProblem,
  duplicateCount,
  duplicateAnswerConflictCount,
  uniqueOutputRecords: uniqueRecords.length,
  recoveredFiles: fileStats.filter((item) => item.recovered).map((item) => item.file),
  fileStats,
};

process.stdout.write(`${JSON.stringify(summary, null, 2)}\n`);
