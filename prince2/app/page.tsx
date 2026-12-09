import { redirect } from 'next/navigation';
import {authorized} from '../lib/server/supabase';
import Academy from '../components/Academy';
import {modules,questions,glossary,plan} from '../lib/content';
export const dynamic='force-dynamic';
export default async function Page(){if(!await authorized())redirect('/login');return <Academy modules={modules} questions={questions} glossary={glossary} plan={plan}/>;}
