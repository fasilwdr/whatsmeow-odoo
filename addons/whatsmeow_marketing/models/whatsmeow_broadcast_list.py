from odoo import _, api, fields, models


class WhatsmeowBroadcastList(models.Model):
    """A named audience of broadcast contacts — the WhatsApp answer to a
    mailing list. Membership goes through `whatsmeow.broadcast.subscription`,
    so a contact can leave one list without leaving them all."""
    _name = "whatsmeow.broadcast.list"
    _description = "WhatsApp Broadcast List"
    _order = "name, id"

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)
    user_id = fields.Many2one(
        "res.users", string="Owner", required=True, index=True,
        default=lambda self: self.env.user,
    )
    contact_ids = fields.Many2many(
        "whatsmeow.broadcast.contact", "whatsmeow_broadcast_subscription",
        "list_id", "contact_id", string="Contacts",
    )
    subscription_ids = fields.One2many(
        "whatsmeow.broadcast.subscription", "list_id", string="Subscriptions",
    )
    contact_count = fields.Integer(compute="_compute_counts")
    optout_count = fields.Integer(compute="_compute_counts", string="Opted Out")
    note = fields.Text(string="Notes")

    _sql_constraints = [
        ("name_owner_uniq", "UNIQUE (name, user_id)",
         "You already have a broadcast list with that name."),
    ]

    def _compute_counts(self):
        # One grouped read for the whole recordset rather than a search per
        # record — the same lesson whatsmeow_discuss._compute_channel_count
        # applies to its smart button.
        Subscription = self.env["whatsmeow.broadcast.subscription"]

        def count_by_list(domain):
            return {
                group["list_id"][0]: group["list_id_count"]
                for group in Subscription.read_group(domain, ["list_id"], ["list_id"])
                if group["list_id"]
            }

        totals = count_by_list([("list_id", "in", self.ids)])
        opted = count_by_list([("list_id", "in", self.ids),
                               ("contact_id.optout", "=", True)])
        for rec in self:
            rec.contact_count = totals.get(rec.id, 0)
            rec.optout_count = opted.get(rec.id, 0)

    def action_view_contacts(self):
        self.ensure_one()
        return {
            "type": "ir.actions.act_window",
            "name": _("Broadcast Contacts"),
            "res_model": "whatsmeow.broadcast.contact",
            "view_mode": "tree,form",
            "domain": [("list_ids", "in", self.id)],
            "context": {"default_list_ids": [(4, self.id)]},
        }

    def _sendable_contacts(self):
        """Contacts of these lists a campaign may actually message.

        Opted-out contacts are dropped here as well as at trace resolution:
        this is what makes the count on the list honest before anyone presses
        send.
        """
        return self.env["whatsmeow.broadcast.contact"].search([
            ("list_ids", "in", self.ids),
            ("optout", "=", False),
            ("phone_tail", "!=", False),
        ])
