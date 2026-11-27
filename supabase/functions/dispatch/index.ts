// Supabase Edge Function: puente seguro entre el panel móvil y GitHub Actions.
// El token de GitHub nunca llega al navegador: vive como secreto de Supabase.
//   supabase secrets set GH_TOKEN=github_pat_xxx GH_REPO=usuario/tridente
import {createClient} from 'npm:@supabase/supabase-js@2';

const cors = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Headers': 'authorization, x-client-info, apikey, content-type',
  'Access-Control-Allow-Methods': 'POST, OPTIONS',
};
const STEPS = ['all', 'analyze', 'script', 'voice', 'render', 'caption', 'verify', 'settle'];

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), {status, headers: {...cors, 'Content-Type': 'application/json'}});

Deno.serve(async (req) => {
  if (req.method === 'OPTIONS') return new Response('ok', {headers: cors});
  try {
    const supabase = createClient(Deno.env.get('SUPABASE_URL')!, Deno.env.get('SUPABASE_ANON_KEY')!, {
      global: {headers: {Authorization: req.headers.get('Authorization') ?? ''}},
    });
    const {data: userData} = await supabase.auth.getUser();
    if (!userData?.user) return json({error: 'No autenticado'}, 401);
    const {data: isAdmin} = await supabase.rpc('is_admin');
    if (!isAdmin) return json({error: 'Sin permisos'}, 403);

    const body = await req.json();
    const repo = Deno.env.get('GH_REPO');
    const token = Deno.env.get('GH_TOKEN');
    const ref = Deno.env.get('GH_REF') ?? 'main';
    const gh = (path: string, init: RequestInit = {}) =>
      fetch(`https://api.github.com/repos/${repo}${path}`, {
        ...init,
        headers: {
          Authorization: `Bearer ${token}`,
          Accept: 'application/vnd.github+json',
          'X-GitHub-Api-Version': '2022-11-28',
          'Content-Type': 'application/json',
        },
      });

    if (body.action === 'status') {
      const r = await gh('/actions/runs?per_page=6');
      const d = await r.json();
      return json(
        (d.workflow_runs ?? []).map((w: Record<string, unknown>) => ({
          name: w.name, status: w.status, conclusion: w.conclusion, created_at: w.created_at, url: w.html_url,
        })),
      );
    }

    const step = String(body.step ?? 'all');
    if (!STEPS.includes(step)) return json({error: 'Paso no válido'}, 400);
    const inputs: Record<string, string> = {step};
    if (body.run_id) inputs.run_id = String(body.run_id);
    if (body.date) inputs.date = String(body.date);
    if (body.only) inputs.only = 'true';
    const r = await gh('/actions/workflows/pipeline.yml/dispatches', {method: 'POST', body: JSON.stringify({ref, inputs})});
    if (r.status !== 204) return json({error: `GitHub respondió ${r.status}: ${await r.text()}`}, 502);
    return json({ok: true, step});
  } catch (e) {
    return json({error: String(e)}, 500);
  }
});
