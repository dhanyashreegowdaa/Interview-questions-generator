import { serve } from "https://deno.land/std@0.168.0/http/server.ts";

const corsHeaders = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type, x-supabase-client-platform, x-supabase-client-platform-version, x-supabase-client-runtime, x-supabase-client-runtime-version",
};

serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: corsHeaders });

  try {
    const { file, filename } = await req.json();
    if (!file || !filename) {
      return new Response(JSON.stringify({ error: "Missing file or filename" }), {
        status: 400, headers: { ...corsHeaders, "Content-Type": "application/json" },
      });
    }

    const ext = filename.toLowerCase().split(".").pop();
    if (!["pdf", "docx"].includes(ext!)) {
      return new Response(JSON.stringify({ error: "Only PDF and DOCX files are supported" }), {
        status: 400, headers: { ...corsHeaders, "Content-Type": "application/json" },
      });
    }

    // Decode the base64 file
    const bytes = Uint8Array.from(atob(file), (c) => c.charCodeAt(0));
    
    // Extract text based on file type
    let resumeText = "";
    if (ext === "pdf") {
      // For PDF: extract readable ASCII text heuristically
      const raw = new TextDecoder("utf-8", { fatal: false }).decode(bytes);
      // Extract text between BT/ET blocks or parentheses in PDF stream
      const textParts: string[] = [];
      const parenRegex = /\(([^)]+)\)/g;
      let m;
      while ((m = parenRegex.exec(raw)) !== null) {
        const t = m[1].replace(/\\[nrt]/g, " ").trim();
        if (t.length > 1 && /[a-zA-Z]/.test(t)) textParts.push(t);
      }
      resumeText = textParts.join(" ");

      // Fallback: just grab printable strings
      if (resumeText.length < 100) {
        const printable = raw.match(/[\x20-\x7E]{4,}/g) || [];
        resumeText = printable
          .filter(s => /[a-zA-Z]{2,}/.test(s) && !/^[%\/\[\]<>{}]+$/.test(s))
          .join(" ");
      }
    } else {
      // DOCX: it's a zip, extract word/document.xml text
      // Simple approach: find XML text content
      const raw = new TextDecoder("utf-8", { fatal: false }).decode(bytes);
      const xmlTextRegex = /<w:t[^>]*>([^<]+)<\/w:t>/g;
      const parts: string[] = [];
      let m;
      while ((m = xmlTextRegex.exec(raw)) !== null) {
        parts.push(m[1]);
      }
      resumeText = parts.join(" ");
      
      if (resumeText.length < 50) {
        const printable = raw.match(/[\x20-\x7E]{4,}/g) || [];
        resumeText = printable.filter(s => /[a-zA-Z]{2,}/.test(s)).join(" ");
      }
    }

    if (resumeText.length < 30) {
      return new Response(JSON.stringify({ error: "Could not extract enough text from the resume. Please try a different file." }), {
        status: 400, headers: { ...corsHeaders, "Content-Type": "application/json" },
      });
    }

    // Truncate to fit context
    resumeText = resumeText.slice(0, 8000);

    const LOVABLE_API_KEY = Deno.env.get("LOVABLE_API_KEY");
    if (!LOVABLE_API_KEY) throw new Error("LOVABLE_API_KEY not configured");

    const systemPrompt = `You are an expert technical interviewer. Given a resume, you must:
1. Extract the candidate's skills and projects
2. Generate tailored interview questions ONLY based on the resume content
3. Do NOT generate generic questions - every question must reference specific skills/projects from the resume
4. Avoid repetition

Return ONLY valid JSON in this exact format:
{
  "skills": [
    {
      "name": "Skill Name",
      "questions": {
        "basic": ["q1", "q2"],
        "intermediate": ["q1", "q2"],
        "advanced": ["q1", "q2"],
        "scenario": ["q1", "q2"]
      }
    }
  ],
  "project_questions": ["q1", "q2", "q3"],
  "hr_questions": ["q1", "q2", "q3"]
}

Rules:
- Generate 2-3 questions per difficulty level per skill
- Project questions should ask about specific projects mentioned
- HR questions should relate to the candidate's experience level and background
- Questions must be realistic interview-level
- Return ONLY the JSON, no markdown, no explanation`;

    const aiResponse = await fetch("https://ai.gateway.lovable.dev/v1/chat/completions", {
      method: "POST",
      headers: {
        Authorization: `Bearer ${LOVABLE_API_KEY}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        model: "google/gemini-3-flash-preview",
        messages: [
          { role: "system", content: systemPrompt },
          { role: "user", content: `Here is the resume text:\n\n${resumeText}` },
        ],
      }),
    });

    if (!aiResponse.ok) {
      if (aiResponse.status === 429) {
        return new Response(JSON.stringify({ error: "Rate limited. Please try again in a moment." }), {
          status: 429, headers: { ...corsHeaders, "Content-Type": "application/json" },
        });
      }
      if (aiResponse.status === 402) {
        return new Response(JSON.stringify({ error: "AI credits exhausted. Please add funds." }), {
          status: 402, headers: { ...corsHeaders, "Content-Type": "application/json" },
        });
      }
      const errText = await aiResponse.text();
      console.error("AI error:", aiResponse.status, errText);
      throw new Error("AI processing failed");
    }

    const aiData = await aiResponse.json();
    let content = aiData.choices?.[0]?.message?.content || "";
    
    // Strip markdown code fences if present
    content = content.replace(/```json\s*/g, "").replace(/```\s*/g, "").trim();

    const parsed = JSON.parse(content);

    return new Response(JSON.stringify(parsed), {
      headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  } catch (e) {
    console.error("Error:", e);
    return new Response(JSON.stringify({ error: e instanceof Error ? e.message : "Unknown error" }), {
      status: 500, headers: { ...corsHeaders, "Content-Type": "application/json" },
    });
  }
});
