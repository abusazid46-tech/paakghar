"""Central model registry so Base.metadata and Alembic discover all tables."""
from app.modules.subscriptions.models import (  # noqa: F401
    FeatureFlag,
    Subscription,
    SubscriptionPlan,
    SubscriptionTransaction,
)
from app.modules.tenants.models import Tenant  # noqa: F401
from app.modules.branches.models import Branch  # noqa: F401
from app.modules.roles.models import (  # noqa: F401
    Permission,
    Role,
    RolePermission,
    UserBranchAccess,
    UserRole,
)
from app.modules.users.models import PasswordResetToken, RefreshSession, User  # noqa: F401
from app.modules.audit.models import (  # noqa: F401
    AuditLog,
    IdempotencyRecord,
    Notification,
    SupportTicket,
)
from app.modules.tables.models import (  # noqa: F401
    DiningTable,
    FloorSection,
    QRCode,
    SessionGuest,
    TableSession,
)
from app.modules.menu.models import (  # noqa: F401
    MenuAvailability,
    MenuCategory,
    MenuItem,
    MenuItemModifierGroup,
    MenuVariant,
    Modifier,
    ModifierGroup,
)
from app.modules.kitchen.models import (  # noqa: F401
    KitchenStation,
    KitchenTicket,
    KitchenTicketItem,
)
from app.modules.orders.models import (  # noqa: F401
    Order,
    OrderItem,
    OrderItemModifier,
    OrderStatusHistory,
)
from app.modules.billing.models import (  # noqa: F401
    Discount,
    Invoice,
    InvoiceItem,
    TaxRule,
)
from app.modules.payments.models import (  # noqa: F401
    Payment,
    PaymentAllocation,
    PaymentWebhookEvent,
    Refund,
)
from app.modules.inventory.models import (  # noqa: F401
    GoodsReceipt,
    Ingredient,
    PurchaseOrder,
    PurchaseOrderItem,
    Recipe,
    RecipeIngredient,
    StockMovement,
    Supplier,
    WastageRecord,
)
from app.modules.customers.models import (  # noqa: F401
    Campaign,
    Coupon,
    Customer,
    LoyaltyAccount,
    LoyaltyTransaction,
)
