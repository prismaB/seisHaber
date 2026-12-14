type Schema = Record<string, unknown>;
const text = { type: 'string' };
const id = { type: 'string', format: 'uuid' };
const date = { type: 'string', format: 'date-time' };
const boolean = { type: 'boolean' };
const integer = { type: 'integer' };
const role = { type: 'string', enum: ['ADMIN', 'EDITOR', 'VIEWER'] };
const status = { type: 'string', enum: ['NEW', 'IN_REVIEW', 'SUMMARIZED', 'ARCHIVED'] };
const object = (properties: Record<string, Schema>, required: string[] = []): Schema => ({ type: 'object', properties, required });
const ref = (name: string): Schema => ({ $ref: `#/components/schemas/${name}` });
const page = (name: string): Schema => object({ items: { type: 'array', items: ref(name) }, total: integer, page: integer, pageSize: integer });
const parameter = (name: string, schema: Schema = text, location = 'query') => ({ name, in: location, required: location === 'path', schema });
const paging = [parameter('page', { type: 'integer', minimum: 1 }), parameter('pageSize', { type: 'integer', minimum: 1, maximum: 100 })];
const schemas = {
  User: object({ id, username: {...text,nullable:true}, mustChangePassword:boolean, email: {...text,nullable:true}, name: text, clubPosition: text, role, active: boolean, createdAt: date }),
  Source: object({ id, externalId: text, username: text, displayName: text, accountUrl: text, enabled: boolean, intervalMinutes: integer, lastAttemptAt: date, lastSuccessAt: date, lastError: text, createdAt: date, updatedAt: date }),
  News: object({ id, title:{...text,nullable:true}, externalPostId: text, sourceId: id, content: text, url: text, publishedAt: date, collectedAt: date, status, saved: boolean, source: ref('Source') }),
  Summary: object({ id, newsId: id, title: text, body: text, editedTitle: text, editedBody: text, provider: text, version: text, createdBy: id, createdAt: date, updatedAt: date, news: ref('News') }),
  Job: object({ id, newsId: id, createdBy: id, status: { type: 'string', enum: ['PENDING', 'PROCESSING', 'COMPLETED', 'FAILED'] }, error: text, createdAt: date, updatedAt: date }),
  Run: object({ id, sourceId: id, status: text, startedAt: date, finishedAt: date, fetchedCount: integer, insertedCount: integer, duplicateCount: integer, error: text }),
  Activity: object({ id, userId: id, action: text, resourceType: text, targetId: text, metadata: { type: 'object' }, createdAt: date }),
  Error: object({ statusCode: integer, message: text, error: text }),
  Session: object({ user: ref('User'), csrfToken: text }),
};
const paths: Record<string, Record<string, unknown>> = {};
function route(path: string, method: string, summary: string, response: Schema, body?: Schema, parameters: unknown[] = [], publicRoute = false) {
  const code = method === 'post' ? '201' : '200';
  const responses: Record<string, unknown> = { [code]: { description: 'Success', content: { 'application/json': { schema: response } } } };
  for (const error of [400, 401, 403, 404, 409, 429, 503]) responses[error] = { description: 'Validated error response', content: { 'application/json': { schema: ref('Error') } } };
  paths[path] ??= {};
  paths[path][method] = { summary, security: publicRoute ? [] : [{ session: [] }], parameters: [...(path.includes('{id}') ? [parameter('id', id, 'path')] : []), ...parameters, ...(!publicRoute && method !== 'get' ? [parameter('X-CSRF-Token', text, 'header')] : [])], responses, ...(body ? { requestBody: { required: true, content: { 'application/json': { schema: body } } } } : {}) };
}
route('/auth/login', 'post', 'Log in; requires configured Origin header', ref('Session'), object({ username:text, email:text, password:text }, ['password']), [], true);
route('/auth/me', 'get', 'Current authenticated user and CSRF token', ref('Session'));
route('/auth/logout', 'post', 'Destroy current session', object({ ok: boolean }));
route('/auth/change-password', 'post', 'Change password and revoke sessions', object({ ok: boolean }), object({ currentPassword: text, newPassword: { type: 'string', minLength: 12, maxLength: 128 } }, ['currentPassword', 'newPassword']));
route('/news', 'get', 'List news', page('News'), undefined, [...paging, ...['search', 'sourceId', 'status', 'saved'].map(name => parameter(name))]);
route('/news/{id}', 'get', 'Original news and summaries', ref('News'));
route('/news/{id}', 'patch', 'Editor: update editorial state', ref('News'), object({ status, saved: boolean }));
route('/news/{id}/summarize', 'post', 'Editor: currently returns 503 because no eligible provider is configured', ref('Job'));
route('/summaries', 'get', 'List completed summaries', page('Summary'));
route('/summaries/{id}', 'get', 'Summary detail', ref('Summary'));
route('/summaries/{id}', 'patch', 'Editor: edit prepared summary', ref('Summary'), object({ editedTitle: text, editedBody: text }, ['editedTitle', 'editedBody']));
route('/summarization-jobs/{id}', 'get', 'Persistent job state', ref('Job'));
route('/sources', 'get', 'Administrator: list sources', page('Source'));
route('/sources', 'post', 'X source creation disabled', ref('Source'), object({ username: { type: 'string', pattern: '^[A-Za-z0-9_]{1,15}$' }, intervalMinutes: { type: 'integer', minimum: 15, maximum: 10080 } }, ['username']));
route('/sources/{id}', 'patch', 'Administrator: configure collection', ref('Source'), object({ enabled: boolean, intervalMinutes: { type: 'integer', minimum: 15, maximum: 10080 } }));
route('/sources/{id}/collect', 'post', 'X collection disabled', ref('Run'));
route('/collection/runs', 'get', 'Administrator: recent collection history', page('Run'));
route('/collection/runs/{id}', 'get', 'Administrator: collection result', ref('Run'));
route('/users', 'get', 'Administrator: list members', page('User'));
route('/users', 'post', 'Administrator: create member', ref('User'), object({ username: text, password: { type: 'string', minLength: 12, maxLength: 128 }, name: text, clubPosition: text, role }, ['username', 'password', 'name', 'clubPosition', 'role']));
route('/users/{id}', 'patch', 'Administrator: edit member; self permission changes prohibited', ref('User'), object({ name: text, clubPosition: text, role, active: boolean }));
route('/users/{id}/revoke-sessions', 'post', 'Administrator: revoke member sessions', object({ ok: boolean }));
route('/activity', 'get', 'Administrator: recent immutable activity', page('Activity'));
route('/settings', 'get', 'Configured integration status; never returns credentials', object({ xConfigured: boolean, summarizationAvailable: boolean, summarizationReason: text }));
route('/health', 'get', 'Liveness and MySQL connectivity', object({ status: text }), undefined, [], true);
route('/openapi.json', 'get', 'Administrator: OpenAPI specification', { type: 'object' });
export const openApiDocument = { openapi: '3.0.3', info: { title: 'seisHaber private API', version: '2.0.0', description: 'Private session API. Authenticated mutations require the configured Origin and X-CSRF-Token returned by auth/me. Secrets are never returned.' }, servers: [{ url: '/api' }], components: { schemas, securitySchemes: { session: { type: 'apiKey', in: 'cookie', name: 'connect.sid' } } }, security: [{ session: [] }], paths };
