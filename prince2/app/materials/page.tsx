import {redirect} from 'next/navigation';
import {authorized} from '../../lib/server/supabase';
import Materials from './ui';
export const dynamic='force-dynamic';
export default async function Page(){if(!await authorized())redirect('/login');return <Materials/>}
