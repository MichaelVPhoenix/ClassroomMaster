# Plan: load classes directly from iSAMS

Written 2026-12-22. Nothing of this is built yet.

## Goal

Choose a teaching set in the app and get its students and photos, without saving an HTML page first.
Later, update the class with one click when students join or leave, **without losing the seating plan**.

## Recommendation

1. Ask the school's iSAMS administrator for read-only access (questions below). Everything else depends on the answer.
2. Meanwhile, build "Update class". It needs no access and helps the HTML import too.
3. Then connect the app to the iSAMS **REST API**, for your own computer only.

If the school does not want its key on a teacher's computer, use option B or C below. Steps 1 and 2 stay the same.

## How iSAMS and Salamander fit together

Salamander is not the iSAMS API. It is a separate product by SalamanderSoft that takes data from systems such as iSAMS and
creates accounts, groups, Teams and Google Classrooms from it. For this app it only matters for option C.

| Way | What it gives | Suitable? |
|---|---|---|
| **A. iSAMS REST API** | Single sets, their students, photos | **Yes**, recommended |
| iSAMS Batch API | Exports for the whole school | No: far more data than needed. Since 2026-11-02 it also needs a client secret |
| **B. Export by the school's IT** | A script on a school server holds the key and writes a small file per teacher. The app reads that file | Good if the key must not leave the server |
| **C. Microsoft 365** | If Salamander or School Data Sync creates Teams classes, the teacher signs in and sees only their own classes | Good if A is refused. Student IDs and photos still have to be checked |

## What the REST API offers

| Purpose | Address |
|---|---|
| Sign in with client ID and secret | `/auth/connect/token` (client credentials, scope `restapi`) |
| All teaching sets | `/api/teaching/sets`: `id`, `name`, `code`, `teacherId`, `associatedTeacherIds` |
| Members of a set | `/api/teaching/sets/{id}/setList`: `schoolId` only |
| One student | `/api/students/{schoolId}`: `forename`, `surname`, `preferredName` and much more |
| Photo of a student | `/api/students/{schoolId}/photos/current` |

These come from the source code of an open-source package that is generated from the iSAMS specification.
The official documentation needs a sign-in, so **check them against the school's own system first**.

## The main risk: the key

The key belongs to the school, not to one teacher. As far as the sources show, it can be limited to areas (students, teaching)
and to reading, but not to one teacher's sets. Whoever has it can probably read every student's record. Therefore:

- The key is never put into the code, the `.exe`, `settings.json`, the log or git. The user enters it once, and Windows Credential Manager keeps it.
- The access is read-only, and only for students and teaching. No HR, medical or SEND areas.
- The app asks only for the students of the chosen set. It keeps school ID, names and photo, and drops everything else at once.
- Answers from iSAMS are never written to the log. Only `https` addresses are accepted.
- The `.exe` is not passed on to colleagues with a key. For several teachers, use option B or C.
- The school's data protection officer should agree before real data is loaded.

## Questions for the iSAMS administrator

Ready to send:

> I use a small desktop program for my seating plans and would like to load my own teaching sets from iSAMS.
>
> 1. Can we get REST API access, read-only, for students (with photos) and teaching sets only? As I understand it, this is requested from iSAMS Support. Does it cost anything?
> 2. Can the access be limited to my sets, or to our network?
> 3. May the client ID and secret be stored on my school computer, protected by Windows? If not, could a script on a school server write a small file with my sets?
> 4. Does Salamander or School Data Sync create Teams classes for our sets?
> 5. Is "School ID" on the Set List page the same as `schoolId` in the API?
> 6. Does this need approval by the data protection officer?
> 7. Is there a test system with made-up students?

One person working in school IT mentions about £2,000 per year for REST access. That is not confirmed.

## Steps

Each step goes through review, fixes, tests and documentation as usual.

### 1. "Update class" (needs no access)

- Today an import over a class replaces its seating plan. The new action compares by student ID and shows the result first: joined, left, name changed.
- Whoever stays keeps seat and own photo. New students get no seat. Students who left are removed only after a yes.
- An empty answer or one without names changes nothing.
- **Done when** a class updated from a second HTML export keeps all seats of the students who stayed.

### 2. Connection (needs the answers)

- New file `isams_client.py`: sign in, list sets, members, one student, photo. It only reads.
- Clear messages for: no network, wrong key, no permission, too many requests, server error.
- Tests run against a small made-up server on this computer, never against the school.
- **Done when** a test connection to the school lists the sets. This is also when addresses and field names are checked.

### 3. Import window

- The Home tab gets "Import from iSAMS" next to the HTML import, which stays.
- Pick your sets from a list. The app remembers the `teacherId` of the sets you pick and shows those of the same teacher first, so it needs no access to staff data.
- Loading runs in the background, so that the window does not freeze, and can be cancelled. Nothing is saved until everything has arrived.
- It hands over the same data as `HTMLClassParser`, so the rest of the import stays as it is.
- `settings.json` gets the set's `id`, so that "Update class" finds the set again even if it was renamed. Old classes still open.

### 4. Photos

- Photos are saved in the folder of the class, so deleting the class deletes them too.
- A photo chosen by hand is not replaced. A missing photo is no error.

### 5. Trial and `.exe`

- First one set, compared with the HTML export of the same day: same students, same IDs.
- Then build the `.exe` and check that it contains no key.

**Later, if wanted:** tutor groups. The API shows a student's tutor and form, but finding a group probably means reading all students. Until then, use the HTML import.

## Still unknown

- Price, request limits, and whether the key can be limited to one teacher or to a network
- Whether School ID in the export and `schoolId` in the API are the same. "Update class" depends on it for classes that already exist
- Which size and format the photos have
- Whether the school uses Salamander, and whether it creates real Teams classes

## Sources

- iSAMS package with addresses and fields, and the change of 2026-11-02: <https://github.com/spkm/isams-api>
- Who sets up access, and photos only through REST: <https://www.wonde.com/wp-content/uploads/iSAMS-Batch-API-Integration-Guide-1.pdf>
- Official documentation (sign-in needed): <https://developer.isams.com>
- Salamander: <https://www.salamandersoft.co.uk/products/integration-suite-trusts/>, <https://www.salamandersoft.co.uk/active-directory/>
- Microsoft 365 classes: <https://learn.microsoft.com/graph/api/resources/education-overview>
- Data protection in schools (England): <https://www.gov.uk/guidance/data-protection-in-schools/sharing-personal-data>
