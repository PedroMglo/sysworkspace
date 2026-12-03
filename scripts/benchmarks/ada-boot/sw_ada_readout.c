// SPDX-License-Identifier: GPL-2.0-only
/* One exact device, seven read-only MMIO samples while runtime-active.
 * Offsets follow gpu-unlock-ada d28c4854 diagnostics/peek/gpu_peek.c.
 * No PCI/BAR writes, binding, device enable, firmware execution or reset.
 */
#include <linux/init.h>
#include <linux/io.h>
#include <linux/module.h>
#include <linux/pci.h>
#include <linux/pm_runtime.h>

static int __init sw_ada_readout_init(void)
{
	static const struct { const char *name; u32 offset; } regs[] = {
		{ "FEAT_PLM", 0x823804 }, { "READOUT1", 0x823818 },
		{ "SS0", 0x82381c }, { "SS1", 0x823820 },
		{ "FECS_OVERRIDE", 0x409664 }, { "FECS_READOUT1", 0x409668 },
		{ "SM_ISSUE_RATE_MODIFIER", 0x504204 },
	};
	struct pci_dev *pdev = pci_get_domain_bus_and_slot(0, 0xc4, PCI_DEVFN(0, 0));
	void __iomem *bar;
	int ret = -ENODEV;
	unsigned int i;
	if (!pdev)
		return ret;
	if (pdev->vendor != PCI_VENDOR_ID_NVIDIA || pdev->device != 0x28a0 ||
	    pdev->current_state != PCI_D0 || pci_resource_len(pdev, 0) < 0x823824)
		goto put;
	ret = pm_runtime_get_if_active(&pdev->dev);
	if (ret <= 0) {
		ret = -EBUSY;
		goto put;
	}
	bar = pci_iomap(pdev, 0, 0);
	if (!bar) {
		ret = -ENOMEM;
		goto power;
	}
	for (i = 0; i < ARRAY_SIZE(regs); i++)
		pr_info("sw_ada_readout: %s=%#010x offset=%#x\n", regs[i].name,
			ioread32(bar + regs[i].offset), regs[i].offset);
	pci_iounmap(pdev, bar);
	ret = 0;
power:
	pm_runtime_put(&pdev->dev);
put:
	pci_dev_put(pdev);
	return ret;
}
static void __exit sw_ada_readout_exit(void) { }
module_init(sw_ada_readout_init);
module_exit(sw_ada_readout_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Bounded read-only PX13 Ada speed-select diagnostic");
