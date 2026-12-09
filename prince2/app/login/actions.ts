'use server';
import {redirect} from 'next/navigation';
import {configuration,serverClient} from '../../lib/server/supabase';
export async function login(form:FormData){
  const config=configuration();if(!config)redirect('/login?error=unconfigured');
  const email=String(form.get('email')||'').trim();const password=String(form.get('password')||'');
  if(!email||!password)redirect('/login?error=invalid');
  try {const client=await serverClient();const {data,error}=await client.auth.signInWithPassword({email,password});
    if(error||!data.user||data.user.id!==config.allowed){await client.auth.signOut();redirect('/login?error=invalid');}
  } catch(e){if(typeof e==='object'&&e!==null&&'digest' in e)throw e;redirect('/login?error=invalid');}
  redirect('/');
}
