import 'server-only';
import { createServerClient } from '@supabase/ssr';
import { cookies } from 'next/headers';

export function configuration() {
  const url = process.env.SUPABASE_URL;
  const key = process.env.SUPABASE_PUBLISHABLE_KEY;
  const allowed = process.env.PRINCE2_ALLOWED_USER_ID;
  if (!url || !key || !allowed || !/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(allowed)) return null;
  try { const u = new URL(url); if (u.protocol !== 'https:') return null; } catch { return null; }
  return {url,key,allowed};
}
export async function serverClient() {
  const config = configuration();
  if (!config) throw new Error('Private service is not configured');
  const jar = await cookies();
  return createServerClient(config.url, config.key, {cookies:{
    getAll(){ return jar.getAll(); },
    setAll(values){ try { for(const {name,value,options} of values) jar.set(name,value,{...options,httpOnly:true,secure:process.env.NODE_ENV==='production',sameSite:'lax',path:'/'}); } catch { /* Server components cannot set cookies; middleware refreshes them. */ } }
  }});
}
export async function authorized() {
  const config=configuration(); if(!config) return null;
  try {const client=await serverClient();const {data,error}=await client.auth.getUser();if(error||!data.user||data.user.id!==config.allowed)return null;return {client,user:data.user};} catch {return null;}
}
export function sameOrigin(request:Request) {
  const origin=request.headers.get('origin');
  const host=request.headers.get('host');
  if(!origin || !host) return false;
  try{return new URL(origin).host===host;}catch{return false;}
}
