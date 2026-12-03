// SPDX-License-Identifier: GPL-2.0-only
/* Temporary runtime-PM reference, acquired while the exact GPU is unbound.
 * Does not enable hardware, modify MMIO, bind a driver or reset the device.
 * Normal runtime-PM resumes when this diagnostic module is unloaded.
 */
#include <linux/init.h>
#include <linux/module.h>
#include <linux/pci.h>
#include <linux/pm_runtime.h>

static struct pci_dev *held;

static int __init sw_ada_hold_init(void)
{
	held = pci_get_domain_bus_and_slot(0, 0xc4, PCI_DEVFN(0, 0));
	if (!held)
		return -ENODEV;
	if (held->vendor != PCI_VENDOR_ID_NVIDIA || held->device != 0x28a0 ||
	    held->current_state != PCI_D0 || held->driver) {
		pci_dev_put(held);
		held = NULL;
		return -EBUSY;
	}
	pm_runtime_get_noresume(&held->dev);
	pr_info("sw_ada_hold: reference acquired before NVIDIA, usage_count=%d\n",
		atomic_read(&held->dev.power.usage_count));
	return 0;
}

static void __exit sw_ada_hold_exit(void)
{
	pr_info("sw_ada_hold: releasing own runtime-PM reference\n");
	pm_runtime_put(&held->dev);
	pci_dev_put(held);
}
module_init(sw_ada_hold_init);
module_exit(sw_ada_hold_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Temporary exact-PX13 runtime-PM hold for Ada canary");
