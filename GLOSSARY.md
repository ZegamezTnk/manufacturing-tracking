# Manufacturing Tracking: glossary

Tracks each **Order** as it moves through a sequence of production **Steps**, and the **Resources** each Step consumes. Code, UI and docs use these words exactly; the _Avoid_ lists the synonyms that are not used.

## Production structure

**Product**:
Something that can be made. Each Product follows one **Route**.
_Avoid_: Item, SKU

**Route**:
The fixed sequence of **Steps** used to make one **Product**.
_Avoid_: Workflow, pipeline, process

**Step**:
One stage of work in a **Route**, with its own **Standard Consumption** and **Capacity**.
_Avoid_: Stage, station, phase

**Capacity**:
The maximum number of **Orders** a Step can have **In Progress** at the same time.
_Avoid_: Slot, limit

## Order

**Order**:
An instruction to make a quantity of one **Product**. The whole Order moves through every Step of the Route together; it is never split into lots.
_Avoid_: Job, work order, ticket

**Order Status**:
The state of the Order as a whole: Pending, In Production, On Hold, Completed or Cancelled.

**Release**:
Putting a Pending Order onto the line, where it becomes **Queued** at the first Step of its Route.
_Avoid_: Submit, launch

**Due Date**:
The date the Order should be finished. An Order past its Due Date and not yet Completed is overdue.

**On Hold**:
An Order paused while **Queued**. When resumed it is Queued again at the same Step.

**Step Status**:
The state of the Order within its current Step: **Queued**, **In Progress** or **Done**.

**Queued**:
The Order has reached the Step but work has not started.

**In Progress**:
The Order is being worked on at the Step and is using **Resources**.

**Done**:
The Order has finished the Step. It then becomes Queued at the next Step, or Completed if this was the last Step.

**Order Event**:
One recorded change of an Order's state, with its time. Together they form the history used for tracing.
_Avoid_: Log, audit entry

## Resource

**Resource**:
What a Step uses up in production. There are three types: **Material**, **Machine** and **Labour**.

**Material**:
A consumable Resource held in stock and used up, counted in units such as kg or litres.
_Avoid_: Raw material, inventory item

**On Hand**:
The amount of a Material actually in stock. It only goes down when **Actual Consumption** is recorded.

**Reservation**:
Material set aside for an Order when it goes **In Progress**, based on **Standard Consumption**. It is released when the Step is **Done** or the Order is Cancelled.
_Avoid_: Allocation, hold

**Available**:
**On Hand** minus all active **Reservations**: the amount a new Order can still reserve.

**Machine**:
A Resource measured in machine hours.

**Labour**:
A Resource measured in person hours.
_Avoid_: Worker, staff, manpower

**Standard Consumption**:
The amount of a Resource a Step is expected to use per unit of Product.
_Avoid_: BOM, planned usage

**Actual Consumption**:
The amount of a Resource really used when an Order finishes a Step, confirmed or corrected by the user from the value prefilled from Standard Consumption.
_Avoid_: Usage, consumed

**Variance**:
Actual Consumption minus Standard Consumption × the Order's quantity.
