import {afterEach,describe,expect,it,vi} from 'vitest';
import {api,date,text} from './api';
afterEach(()=>vi.unstubAllGlobals());
describe('API boundary',()=>{
 it('sends credentials and propagates sanitized server errors',async()=>{const fetcher=vi.fn().mockResolvedValue(new Response(JSON.stringify({message:'Erişim reddedildi'}),{status:403}));vi.stubGlobal('fetch',fetcher);await expect(api('users')).rejects.toThrow('Erişim reddedildi');expect(fetcher.mock.calls[0]?.[1].credentials).toBe('same-origin')});
 it('uses CSRF returned by the session for mutations',async()=>{const fetcher=vi.fn().mockResolvedValue(new Response(JSON.stringify({csrfToken:'test-token'})));vi.stubGlobal('fetch',fetcher);await api('auth/me');fetcher.mockResolvedValue(new Response('{}'));await api('news/1','PATCH',{saved:true});expect(fetcher.mock.calls[1]?.[1].headers['X-CSRF-Token']).toBe('test-token')});
 it('keeps unknown values out of text rendering',()=>{expect(text({secret:true})).toBe('');expect(date(null)).toBe('—')});
});
