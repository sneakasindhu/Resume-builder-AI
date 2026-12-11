const escapeHtml = (value) =>
  String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");

const section = (title, body) =>
  body
    ? `<section><h2>${escapeHtml(title)}</h2>${body}</section>`
    : "";

export function createResumeHtml(resume) {
  const { candidate } = resume;
  const contacts = [
    candidate.location,
    candidate.phone,
    candidate.email,
    candidate.linkedin ? `LinkedIn: ${candidate.linkedin}` : "",
    candidate.github ? `GitHub: ${candidate.github}` : "",
  ]
    .filter(Boolean)
    .map(escapeHtml)
    .join(" &nbsp;|&nbsp; ");
  const summary = section(
    "Professional Summary",
    resume.professional_summary
      ? `<p>${escapeHtml(resume.professional_summary)}</p>`
      : "",
  );
  const skills = resume.skills
    .filter((group) => group.items.length)
    .map(
      (group) =>
        `<p class="skill"><strong>${escapeHtml(group.category)}:</strong> ${group.items.map(escapeHtml).join(", ")}</p>`,
    )
    .join("");
  const projectItems = resume.projects
    .filter((project) => project.name || project.summary)
    .map(
      (project) =>
        `<p class="project"><strong>${escapeHtml(project.name)}</strong>${project.name && project.summary ? " — " : ""}${escapeHtml(project.summary)}</p>`,
    )
    .join("");
  const internshipItems = resume.internships
    .filter((item) => item.company || item.role || item.duration || item.responsibilities)
    .map(
      (item) =>
        `<p><strong>${escapeHtml(item.company)}</strong>${item.company && item.role ? " | " : ""}${escapeHtml(item.role)}${item.duration ? ` | ${escapeHtml(item.duration)}` : ""}${item.responsibilities ? `<br>${escapeHtml(item.responsibilities)}` : ""}</p>`,
    )
    .join("");
  const educationItems = resume.education
    .filter((item) => item.institution || item.degree || item.specialization)
    .map((item) => {
      const qualification = [item.degree, item.specialization]
        .filter(Boolean)
        .map(escapeHtml)
        .join(" — ");
      const detail = [
        item.institution,
        item.score,
        item.expected_graduation_year
          ? `Expected Graduation: ${item.expected_graduation_year}`
          : "",
      ]
        .filter(Boolean)
        .map(escapeHtml)
        .join(" | ");
      return `<p><strong>${qualification}</strong>${detail ? `<br>${detail}` : ""}</p>`;
    })
    .join("");

  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>${escapeHtml(candidate.name)} — Resume</title>
<style>
@page{size:letter;margin:.48in .62in}
*{box-sizing:border-box}body{font-family:Arial,sans-serif;font-size:8.5pt;line-height:1.2;color:#171c22;margin:0}
header{text-align:center}.name{font-size:21pt;line-height:1.1;font-weight:700;color:#1c2735;margin:0 0 1pt}
.headline{font-size:9.5pt;font-weight:700;color:#414b5a;margin:0 0 2pt}.contact{margin:0 0 4pt}
h2{font-size:9.5pt;color:#1c2735;text-transform:uppercase;border-bottom:.6pt solid #7a8795;padding-bottom:2pt;margin:4pt 0 2pt}
p{margin:0 0 1.5pt}.skill{margin-bottom:.5pt}.project{padding-left:5.75pt;margin-bottom:2pt}
@media screen{body{max-width:7.26in;margin:24px auto;padding:24px;background:white;box-shadow:0 4px 24px #1720331a}}
</style></head><body>
<header><h1 class="name">${escapeHtml(candidate.name)}</h1><p class="headline">${escapeHtml(candidate.headline.toUpperCase())}</p><p class="contact">${contacts}</p></header>
${summary}
${section("Technical Skills", skills)}
${section("Projects", projectItems)}
${section("Internship", internshipItems)}
${section("Education", educationItems)}
</body></html>`;
}
