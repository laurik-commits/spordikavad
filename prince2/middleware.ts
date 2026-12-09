import { createServerClient } from '@supabase/ssr';
import { NextResponse, type NextRequest } from 'next/server';

export async function middleware(request: NextRequest) {
  let response=NextResponse.next({request});
  response.headers.set('Cache-Control','private, no-store');
  const path=request.nextUrl.pathname.replace(/^\/prince2(?=\/|$)/,'') || '/';
  const url=process.env.SUPABASE_URL, key=process.env.SUPABASE_PUBLISHABLE_KEY, allowed=process.env.PRINCE2_ALLOWED_USER_ID;
  if(!url||!key||!allowed||!/^https:\/\//.test(url)||!/^[0-9a-f-]{36}$/i.test(allowed)) {
    if(path==='/login')return response;
    return new NextResponse('Private application is not configured.',{status:503,headers:{'Cache-Control':'no-store'}});
  }
  const supabase=createServerClient(url,key,{cookies:{getAll(){return request.cookies.getAll()},setAll(values){
    for(const {name,value} of values)request.cookies.set(name,value);
    response=NextResponse.next({request});
    response.headers.set('Cache-Control','private, no-store');
    for(const {name,value,options} of values)response.cookies.set(name,value,{...options,httpOnly:true,secure:process.env.NODE_ENV==='production',sameSite:'lax',path:'/'});
  }}});
  let permitted=false;
  try {const {data,error}=await supabase.auth.getUser();permitted=!error&&data.user?.id===allowed;}catch{/* fail closed */}
  if(path==='/login')return response;
  if(!permitted){
    if(path.startsWith('/api/'))return NextResponse.json({error:'Unauthorized'},{status:401,headers:{'Cache-Control':'no-store'}});
    const login=request.nextUrl.clone();login.pathname='/login';login.search='';
    return NextResponse.redirect(login);
  }
  return response;
}
export const config={matcher:['/((?!_next/static|_next/image|favicon.ico).*)']};
