import {batchExport} from "@/lib/api";
export async function GET(_:Request,{params}:{params:Promise<{id:string}>}){
 return batchExport((await params).id)
}
