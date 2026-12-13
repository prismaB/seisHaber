import type {ReactNode} from 'react';
import * as Dialog from '@radix-ui/react-dialog';
export function Modal({title,children,onClose}:{title:string;children:ReactNode;onClose:()=>void}){
 return <Dialog.Root open onOpenChange={open=>{if(!open)onClose()}}><Dialog.Portal><Dialog.Overlay className="modal-shade"/><Dialog.Content className="panel modal-panel" aria-describedby={undefined}><Dialog.Title className="sr-only">{title}</Dialog.Title><Dialog.Close className="close">Kapat</Dialog.Close>{children}</Dialog.Content></Dialog.Portal></Dialog.Root>;
}
