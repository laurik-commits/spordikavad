import {randomUUID} from 'node:crypto';
import {authorized,sameOrigin} from '../../../lib/server/supabase';
export const dynamic='force-dynamic';
const headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'};
export async function GET(){const a=await authorized();if(!a)return Response.json({error:'Unauthorized'},{status:401,headers});const {data,error}=await a.client.from('academy_materials').select('id,name,created_at').order('created_at',{ascending:false});if(error)return Response.json({error:'Could not load materials'},{status:500,headers});return Response.json({materials:data},{headers});}
export async function POST(request:Request){
 if(!sameOrigin(request))return Response.json({error:'Forbidden'},{status:403,headers});const a=await authorized();if(!a)return Response.json({error:'Unauthorized'},{status:401,headers});
 const length=Number(request.headers.get('content-length'));if(!Number.isFinite(length)||length<=0||length>101*1024*1024)return Response.json({error:'File is too large'},{status:413,headers});
 let form:FormData;try{form=await request.formData()}catch{return Response.json({error:'Invalid upload'},{status:400,headers})}
 const file=form.get('file');if(!(file instanceof File)||!file.size||file.size>100*1024*1024||!(/\.(pdf|docx|txt)$/i).test(file.name))return Response.json({error:'Choose a PDF, DOCX or TXT file up to 100 MB'},{status:400,headers});
 const id=randomUUID(),path=`${a.user.id}/${id}`,name=file.name.replace(/[\x00-\x1f\x7f/\\]/g,'').slice(0,200);
 const upload=await a.client.storage.from('academy-private').upload(path,file,{contentType:'application/octet-stream',upsert:false});if(upload.error)return Response.json({error:'Could not store material'},{status:500,headers});
 const row=await a.client.from('academy_materials').insert({id,owner_id:a.user.id,name,storage_path:path});if(row.error){await a.client.storage.from('academy-private').remove([path]);return Response.json({error:'Could not save material metadata'},{status:500,headers})}
 return Response.json({ok:true},{status:201,headers});
}
