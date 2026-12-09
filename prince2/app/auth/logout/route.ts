import {NextResponse} from 'next/server';
import {serverClient,sameOrigin} from '../../../lib/server/supabase';
export async function POST(request:Request){if(!sameOrigin(request))return new Response('Forbidden',{status:403});try{const client=await serverClient();await client.auth.signOut()}catch{/* Fail closed. */}return NextResponse.redirect(new URL('/prince2/login',request.url),303)}
